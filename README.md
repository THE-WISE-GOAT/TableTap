# TableTap

**QR-based ordering and billing for Nepali restaurants — multi-tenant, offline-tolerant, NPR-native.**

TableTap lets a diner scan the QR code on their table (or on a takeaway standee),
browse a menu that works on a weak 3G signal, customise a dish, place the order
straight to the kitchen, and pay with cash, eSewa or Khalti — without waiting for
a waiter to notice them. Owners get one dashboard per restaurant, staff get a
kitchen screen and a cashier view, and every bill is computed in exact NPR
decimals so the numbers on the plate, the bill and the settlement report agree.

> **Repository status.** This is an initial scaffold, not a finished product.
> See [Implementation status](#implementation-status) for exactly what runs today
> versus what is designed but not yet built. The architecture, SOPs and payment
> sandbox instructions below describe the system this repository is being built
> into.

---

## Table of contents

1. [Product overview](#1-product-overview)
2. [Multi-tenant architecture](#2-multi-tenant-architecture)
3. [Why this stack fits Nepal](#3-why-this-stack-fits-nepal)
4. [Access levels and permissions](#4-access-levels-and-permissions)
5. [Repository layout](#5-repository-layout)
6. [Data model](#6-data-model)
7. [Local setup](#7-local-setup)
8. [Environment variables](#8-environment-variables)
9. [Database seeding](#9-database-seeding)
10. [Testing eSewa and Khalti sandboxes](#10-testing-esewa-and-khalti-sandboxes)
11. [Operational SOPs](#11-operational-sops)
12. [Testing and QA](#12-testing-and-qa)
13. [Security, privacy and compliance](#13-security-privacy-and-compliance)
14. [Deployment and operations](#14-deployment-and-operations)
15. [Implementation status](#implementation-status)
16. [Roadmap](#16-roadmap)

---

## 1. Product overview

### The problem

A mid-sized Kathmandu restaurant during Friday dinner service:

- Menus are printed once a quarter, so prices and sold-out items are always stale.
- A table of six waits for someone to take the order, then waits again for the bill.
- Orders are written on a pad, walked to the kitchen, and re-keyed into a POS at
  closing. Every handoff loses or mangles something.
- Bills are added on a calculator. A mistyped digit is a lost argument with a
  customer, and the day's cash never quite matches the day's sales.
- Half the customers want to pay by wallet, and the counter has one QR sticker
  that belongs to the owner's personal eSewa account.
- The Wi-Fi drops twice an hour, which is exactly when the POS is cloud-only.

### What TableTap does

| Moment | What the diner sees | What the restaurant gets |
| --- | --- | --- |
| Scan | Table-specific menu, Nepali/English names, prices in NPR, veg/spice/allergen tags | A table identified without asking |
| Order | Cart with add-ons, spice level, notes; live per-line pricing | A structured order in the kitchen queue, not handwriting |
| Wait | Order status, "call waiter", "request bill" | Fewer interruptions, visible ticket times |
| Pay | Cash, eSewa, Khalti, or pay-at-counter | A payment record tied to an order number |
| Leave | Digital bill with VAT split | Reconciled day, exportable report |

Takeaway works the same way without a table: the standee QR opens
`/r/{slug}/takeaway`, the diner orders ahead, and pays on pickup or online.

### Who it is sold to

Independent restaurants and small chains in Kathmandu, Pokhara, Lalitpur,
Bhaktapur and Chitwan: 15–80 covers, 2–15 tables, one owner who is often also the
manager, and staff who are comfortable with a phone but not with a POS terminal.
Pricing is per outlet per month with a setup fee, and the QR pack is part of the
onboarding, not a separate product.

---

## 2. Multi-tenant architecture

### One deployment, many restaurants

TableTap is a **shared-database, shared-schema** multi-tenant system. Every
restaurant is one row in `restaurants`, identified publicly by a `slug`, and every
tenant-owned table carries a `restaurant_id` foreign key. This is the cheapest
model to operate and the right one at this scale: a single migration covers every
tenant, backups are one job, and cross-tenant reporting for the platform team is
a single query.

The alternative — a schema or database per tenant — buys isolation we do not yet
need (our tenants are not competitors storing regulated records) at the cost of
migrations that fan out across hundreds of schemas. If a large chain ever demands
physical separation, the `restaurant_id` column makes that export mechanical.

### URL grammar

All customer traffic is path-addressed, so a tenant never needs a subdomain, a
DNS record, or an SSL certificate of its own — and the same PWA bundle serves
every restaurant.

| Path | Purpose | Auth |
| --- | --- | --- |
| `/r/{slug}/t/{tableNumber}` | Dine-in menu for one physical table, e.g. `/r/himalayan-spice/t/04` | Anonymous; table session established on scan |
| `/r/{slug}/takeaway` | Takeaway ordering for the outlet | Anonymous |
| `/r/{slug}/order/{orderId}` | Live status for one order (opaque id, not guessable) | Order token |
| `/staff/{slug}/...` | Waiter, kitchen display and cashier screens | Staff JWT + role |
| `/admin/{slug}/...` | Menu, tables, QR, staff, reports, settings | Owner/manager JWT |
| `/api/public/r/{slug}/context` | Menu + table context, gzip + ETag | Table `qr_token` for `dine_in` |
| `/api/public/r/{slug}/orders` | Place an order (server prices it) | Table `qr_token`, or takeaway mode |
| `/api/public/sessions/{id}`, `/api/public/sessions/{id}/bill`, `/api/public/bills/{id}/…` | Live order/bill view, itemised bill, eSewa/Khalti initiate + verify | Opaque UUID capability |
| `/api/auth/login`, `/api/staff/...` | Staff login, KDS feed, stock, tables + QR, order status, live stream, bills, cash | Bearer JWT (`STAFF` or `ADMIN`); `?token=` only for SSE |
| `/api/admin/...` | Menu/category/modifier CRUD, WebP image upload, team, settings, analytics + CSV | Owner JWT (`ADMIN`) |

Rules for slugs and table numbers:

- Lowercase `a-z`, digits and single hyphens; 3–40 characters; immutable after
  go-live (a printed QR must never 404). Renaming a restaurant changes `name`,
  never `slug`.
- Reserved slugs (`admin`, `api`, `app`, `www`, `staff`, `support`, `help`,
  `billing`, `static`, `assets`) are rejected at creation.
- Table numbers are short and human: `01`…`99`, plus `TA` for the takeaway
  counter, with a friendlier label for staff ("Rooftop 4"). Unique per
  restaurant via `UNIQUE (restaurant_id, table_number)`.
- A table number is not a secret. It identifies a table, not a person, and grants
  nothing beyond "may place an order for this table during an open session"; the
  unguessable part is the table's `qr_token`.

### Request lifecycle

```
Diner scans QR
      │  https://order.tabletap.com.np/r/himalayan-spice/t/04
      ▼
┌─────────────────────────────┐
│ React PWA (cached shell)    │
│ 1. Read slug + tableNumber  │
│ 2. GET table context        │
│ 3. GET menu (SW-cached)     │
└──────────────┬──────────────┘
               │  /api/public/r/himalayan-spice/context?...
               ▼
┌──────────────────────────────────────────────────────────┐
│ FastAPI                                                  │
│  TenantResolver: slug   ──► restaurants row (is_active)  │
│  TableResolver : number ──► restaurant_tables row        │
│  Every query then filters WHERE restaurant_id = :tenant  │
└──────────────┬───────────────────────────────────────────┘
               ▼
        PostgreSQL 16
        restaurants ─┬─ users
                     ├─ restaurant_tables ── table_sessions ── orders ── order_items
                     ├─ menu_categories ── menu_items
                     │        └─ modifier_groups ── modifier_options
                     └─ bills ── payments
```

The resolved tenant is put on `request.state` by a middleware (planned, see
[status](#implementation-status)); the public endpoints in this scaffold resolve
it directly from the slug. Either way the rule is the same:

> **`restaurant_id` always comes from the resolved tenant, never from the request
> body, a query parameter or a JWT claim the client can influence.**

### Isolation guarantees

1. **Every tenant-owned model has a non-null `restaurant_id`** with
   `ON DELETE CASCADE` from `restaurants`. There is no "global menu item" table to
   leak through.
2. **Repository functions take the tenant as a required argument.** A helper that
   can be called without a tenant is a bug; code review rejects it.
3. **Staff JWTs carry `sub`, `restaurant_id` and `role`.** A token minted for
   restaurant A and replayed against restaurant B fails the tenant match on the
   first query, even if an endpoint forgets to check it — the query returns
   nothing.
4. **IDs are UUIDv4** so enumeration across tenants is impractical, and
   cross-tenant access additionally returns `404` rather than `403` (do not confirm
   existence).
5. **Defence in depth:** enable PostgreSQL row-level security on tenant tables
   before the first enterprise contract. The application would set
   `app.current_restaurant_id` per transaction, so the policy is
   `USING (restaurant_id = current_setting('app.current_restaurant_id')::uuid)`.
   Not enabled in the scaffold because it complicates the seed and migration path.
6. **No tenant-supplied tax or price math.** Prices come from `menu_items`,
   totals are recomputed server-side from order lines, and the client's claimed
   total is only used to detect tampering.

### QR codes and table binding

Each table row holds a `qr_token` (24 random bytes, rotatable) in addition to its
human table number. The printed URL carries both:

```
https://order.tabletap.com.np/r/himalayan-spice/t/04?k=<qr_token>
```

The short `/r/{slug}/t/{tableNumber}` path keeps the QR small and readable on a
laminated tent card; `?k=` lets the API reject a code copied off an old sticker
or a screenshot. Rotating `qr_token` (staff turnover, a leaked PDF of the QR
pack) invalidates every previously printed copy of that table without changing
the URL people recognise. Regenerating a pack is an admin action that belongs in
`audit_logs` — a table this schema does not yet have; until it lands, the action
is logged by the API with actor, tenant and table id.

---

## 3. Why this stack fits Nepal

Design constraints, stated plainly:

| Constraint in the field | Consequence for the design |
| --- | --- |
| 3G/4G with 200–800 ms latency and frequent stalls; Wi-Fi that drops when the kitchen microwave runs | Menu must render from cache; ordering must survive a dead link |
| Entry-level Android phones, 2–3 GB RAM, Chrome 100+, data at a real cost per GB | Small JS bundle, no heavy admin UI on the customer path, WebP images |
| Load-shedding and router reboots in smaller towns | Server is the source of truth, but the client never blocks on it |
| Staff turnover; training happens in ten minutes during service | One screen per role, big touch targets, no modal mazes |
| Prices in rupees and paisa; 13% VAT; lakh/crore grouping; Devanagari names | `Numeric(10,2)` NPR in the database, `Decimal` in Python, `en-IN` grouping in the UI, UTF-8 everywhere |
| Two dominant wallets (eSewa, Khalti) plus cash and Fonepay QR | Gateway adapters behind one `Payment` model; cash is a first-class method |
| Merchants care about settlement, not API elegance | Every payment row stores the gateway reference and raw payload |

### 3.1 PWA with an offline menu

The customer app is a **Progressive Web App**: installable, but more importantly
cache-first for the things that do not change during a meal.

- The app shell (HTML, JS, CSS, icon) is precached by the Workbox service worker
  generated by `vite-plugin-pwa`.
- **The menu is cached with a `NetworkFirst` strategy and a 3-second network
  timeout** (`vite.config.ts`). On a good link the diner gets fresh prices; on a
  stalled link they get the last good menu within 3 seconds instead of a spinner.
  The cached copy expires after 7 days and is capped at 20 entries, so a phone
  that visits three restaurants does not accumulate stale menus forever.
- Menu images use `CacheFirst` for 30 days — dish photos are content-addressed and
  effectively immutable.
- The cache key is the API path, which contains the slug: restaurants never see
  each other's menus, even on a shared phone.
- **Order submission is queued, not lost.** The cart is written to IndexedDB
  before the first POST, so a dropped connection never loses a basket. The
  ordering endpoint will take a client-generated idempotency key under a unique
  constraint on `orders`, so a retry returns the original order rather than
  creating a second bill. The customer sees "sending…" until the server
  acknowledges.

**Budgets** (enforced by review, measured on a throttled profile):

| Metric | Target |
| --- | --- |
| Menu JSON, 60 items | < 60 KB gzipped |
| First contentful paint, 3G, cold cache | < 2.5 s |
| First contentful paint, warm cache | < 500 ms |
| Customer JS bundle (gzipped) | < 150 KB |
| Above-the-fold images | < 120 KB total |

### 3.2 Images: WebP, three widths, lazy

Dish photos are uploaded once and emitted at 320/640/960 px wide in WebP
(quality ~72), served with `srcset` and `loading="lazy"`, plus a 24 px blurred
placeholder in the JSON so a slow image does not shift the layout. Original
uploads are kept in object storage; phones never download them. AVIF is a future
toggle — WebP is the safe floor for Android 8+.

The API returns `image_url` pointing at the resized variant, never at the
original. An item without a photo renders a category-tinted tile, not a broken
image icon.

### 3.3 Live updates: SSE first, polling always available

Staff screens need to know within a second or two that a table ordered. The
transport is **Server-Sent Events**:

```
GET /api/staff/r/{slug}/stream?token=<staff JWT>   (EventSource cannot set headers)
event: order.created
data: {"order_id": "...", "table_number": "04", "subtotal_npr": "600.00", ...}

: ping    (every 15 s, keeps proxies and phone radios awake)
```

Why SSE rather than WebSockets:

- One-way server→client is all a kitchen display needs. Order acknowledgement
  goes over a normal POST, which is easier to retry and to audit.
- SSE reconnects automatically (`retry: 3000`) and honours `Last-Event-ID`, so a
  two-minute Wi-Fi drop replays the missed events instead of requiring a full
  refetch.
- It survives the cheap routers and captive portals common in restaurants better
  than an upgraded connection, and needs no extra port, protocol or proxy rule.
- Note the browser limit of 6 concurrent HTTP/1.1 connections per origin. The
  staff app uses a single stream per tab (not one per widget), served over HTTP/2
  in production; the customer app does not open a stream at all.

**Polling fallback is not an afterthought.** SSE is the only live transport in
this build; a KDS client must show a visible "Live updates paused" badge when
`EventSource` drops and fall back to re-fetching the order list. A
`GET /api/staff/r/{slug}/orders?updated_since=<iso>` endpoint with exponential
backoff to 30 seconds is the planned fallback — a kitchen must never look live
when it is not.

Scaling note: the stream fan-out is in-process today. Before running more than
one uvicorn worker, add Redis pub/sub (or Postgres `LISTEN/NOTIFY`) so an order
accepted by worker A reaches a display connected to worker B.

### 3.4 Money: NPR `Numeric(10,2)`, never floats

Nepal uses the rupee (NPR), divided into 100 paisa, with lakh/crore digit
grouping (`रू 1,23,45,678.90`). TableTap stores money as **`Numeric(10, 2)`
rupees** — exact decimal, up to 99,999,999.99 — and computes with `Decimal`:

```python
percent_of_npr("450.00", "10.00")   # service charge -> Decimal("45.00")
percent_of_npr("495.00", "13.00")   # VAT            -> Decimal("64.35")
npr_to_paisa("559.35")              # Khalti's unit  -> 55935
rupees_str("559.35")                # eSewa's unit   -> "559.35"
format_npr("12345678.90")           # "रू 1,23,45,678.90"
```

Rules:

1. **No `float` for money anywhere** — not in PostgreSQL, not in Python, not in
   TypeScript, not in JSON. Decimals cross the API as strings (`"220.00"`) and
   Python uses `Decimal`.
2. **Line totals come from the frozen snapshot**, not the live menu: base price
   plus chosen modifier deltas, times quantity. Discounts and service charge
   apply to the subtotal; VAT is computed on the taxable base.
3. **The VAT rate is copied into the bill**, taken from the restaurant's
   `vat_percent` (default 13%) when the bill is generated. Changing the rate next
   month cannot rewrite last month's bills.
4. **The server recomputes every total** from stored prices and the frozen line
   snapshots. The client's number is a hint, never the record.
5. **Rounding happens once per bill component**, half-up at the paisa, so a
   ten-item bill cannot drift by ten paisa.
6. **Gateway conversions are explicit:** Khalti takes paisa (`amount: 55935`);
   eSewa takes rupees as a two-decimal string (`total_amount: "559.35"`). Both
   derive from the same `Decimal`, never from float math.
7. **Amounts are echoed back on verification.** A gateway response whose amount
   does not equal the stored `bills.grand_total_npr` is rejected and logged, even
   if its status says `COMPLETE`.

### 3.5 The backend: FastAPI + async SQLAlchemy + Alembic + Pydantic v2

- **FastAPI** — the workload is I/O-bound (database, gateways, SSE), so async
  Python is the right fit, and the OpenAPI schema doubles as the contract the
  React client is typed against.
- **SQLAlchemy 2.0 async** with `asyncpg` — one engine, connection pooling,
  typed `Mapped[...]` models that mypy and the reviewer can both read.
- **Alembic** — every schema change is a reviewed migration; nobody runs
  `create_all` on a real database.
- **Pydantic v2** — validation in Rust, an order of magnitude faster than v1 for
  the per-request menu serialisation that dominates our CPU time, and the same
  models generate the OpenAPI docs.
- **PostgreSQL 16** — JSONB for menu options and gateway payloads, native enums,
  partial indexes, `LISTEN/NOTIFY` when we need it, and boring, well-understood
  operations on Nepali hosting.

### 3.6 Nepali language and dates

- Menu names and descriptions carry `name_ne` alongside English; the UI falls back
  to English when a translation is missing rather than showing a blank.
- The font stack starts with Inter and Noto Sans Devanagari; both are system or
  bundled, not fetched from a font CDN that may be blocked or slow.
- Timestamps are stored in UTC and displayed in `Asia/Kathmandu` (UTC+05:45 —
  note the 45 minutes; never assume whole-hour offsets). Daily reports group by
  the Kathmandu business day, so a 1 a.m. close-out belongs to the previous day's
  reconciliation.
- Bikram Sambat display dates and the Shrawan fiscal-year boundary are a report
  concern, not a storage concern: timestamps stay UTC, reports convert.

---

## 4. Access levels and permissions

Three access levels, plus one platform-level role that lives outside any tenant.

### 4.1 The three levels

**Customer — anonymous, table-scoped.**
No account, no password, no app install. Scanning a table QR establishes a
short-lived customer session (JWT, ~3 hours, claims: `restaurant_id`, `table_id`,
`session_id`, `scope=customer`). The session can read the menu, place orders for
*that table only*, see the status of *its own* order, request the bill, call a
waiter, and pay. It cannot see other tables, other sessions, costs, margins, staff
data, or any other tenant. Closing the tab does not cancel an order already sent
to the kitchen.

**Staff — authenticated, shift-scoped.**
Employees log in with email plus password (or a 4-digit PIN on a shared counter
tablet, bound to the device and re-entered each shift). One tenant per account.
The schema has exactly two roles, `UserRole.ADMIN` and `UserRole.STAFF`:

| Role | Who | What they operate |
| --- | --- | --- |
| `STAFF` | Floor, kitchen, counter | Open/close tables, take and accept orders, advance preparation, 86 items, take cash, confirm wallet payments, close bills |
| `ADMIN` | Owner, manager | Everything staff can do, plus menu and prices, tables and QR, staff accounts, tax settings, gateway credentials, refunds, reports |

Operational duty (waiter / kitchen / cashier) is a property of the shift, not a
third database role: a small restaurant has three people doing all of it, and a
role table nobody maintains is worse than none. Voids, discounts above the cap
and refunds are gated by an admin PIN entered on the device and verified
server-side, and finer-grained roles are a planned addition once chains need them.

**Admin / Owner — tenant-wide.**
The owner account (and any manager promoted by the owner) configures the
restaurant: menu and prices, tables and QR codes, tax and service charge, staff
accounts and roles, payment gateway credentials, reports, refunds and the audit
log. Owners can do everything a manager can, and only owners can change gateway
credentials or delete a tenant's data.

**Platform superadmin (not a tenant role).**
TableTap staff operating the SaaS: create/suspend tenants, assign or extend
subscriptions, review renewal payments, and open the sandbox tenant as an admin.
It is a separate `platform_admins` table with its own `/api/superadmin` login and
`scope="superadmin"` tokens; tenant ADMIN/STAFF tokens are rejected there, and a
superadmin token is rejected by every tenant route. `seed.py` provisions the
development operator from `SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD` / `SUPERADMIN_NAME`.

### 4.2 Permission matrix

Legend: ✅ allowed · ⚠️ allowed with limits/approval · ❌ denied

| Capability | Customer | Staff | Admin / Owner |
| --- | --- | --- | --- |
| View menu, prices, availability | ✅ | ✅ | ✅ |
| View another table's cart or bill | ❌ | ✅ | ✅ |
| Place an order | ✅ own table / takeaway | ✅ on behalf of a table | ✅ |
| Edit an order before kitchen accept | ⚠️ own, unaccepted | ✅ | ✅ |
| Cancel an order after kitchen accept | ❌ (request only) | ⚠️ reason required | ✅ |
| Accept / reject incoming orders | ❌ | ✅ floor, kitchen | ✅ |
| Advance status (preparing → ready → served) | ❌ | ✅ kitchen, floor | ✅ |
| Toggle item availability (86) | ❌ | ✅ kitchen | ✅ |
| Open / close a table session | ❌ | ✅ floor, counter | ✅ |
| Request the bill | ✅ | ✅ | ✅ |
| Apply a discount | ❌ | ⚠️ admin PIN, ≤ cap | ✅ |
| Void an unpaid item | ❌ | ⚠️ admin PIN, logged | ✅ |
| Refund a paid order | ❌ | ❌ | ✅ admin, logged |
| Record a cash payment | ❌ | ✅ cashier | ✅ |
| Confirm a wallet payment | ❌ | ✅ cashier | ✅ |
| Pay online (eSewa / Khalti) | ✅ | ✅ | ✅ |
| Edit menu, prices, categories, photos | ❌ | ❌ | ✅ |
| Create / edit tables and regenerate QR | ❌ | ❌ | ✅ |
| Create staff accounts, assign roles | ❌ | ❌ | ✅ |
| View shift sales totals | ❌ | ⚠️ own shift, cashier/manager | ✅ |
| View P&L, tax reports, exports | ❌ | ❌ | ✅ |
| Change VAT / service charge | ❌ | ❌ | ✅ owner |
| Change payment gateway credentials | ❌ | ❌ | ✅ owner only |
| View audit log | ❌ | ❌ | ✅ |
| Access another tenant's data | ❌ | ❌ | ❌ (superadmin only) |

Limits that make the ⚠️ rows real:

- A discount above the configured cap (default 10%) needs an admin PIN entered on
  the cashier's device; the PIN is verified server-side, never stored client-side.
- A void after the KOT is printed requires a reason from a fixed list plus an
  admin PIN, and is recorded by the API until the audit table lands.
- Refunds only ever go back to the original method, always with the gateway
  reference, and always by an owner or manager.
- Rate limits: 60 menu reads/min/IP, 10 order submissions/min/table, 5 staff login
  attempts/15 min/account, then exponential lockout.

### 4.3 Token design

| Credential | Lifetime | Where it lives | What it proves |
| --- | --- | --- | --- |
| Table access (`qr_token`) | Until rotated | Printed QR, `?k=` in the URL | "This phone scanned table 04" — required for the dine-in menu and for placing an order |
| Staff access JWT | 15 min | In memory; `?token=` on the stream only | `sub`, `restaurant_id`, `role` (`ADMIN`/`STAFF`), `scope=staff`, re-checked against the database on every request |
| Refresh token | — | — | Not built yet; staff sign in again when the 15-minute token expires |

Tokens are short because the counter tablet is shared and handed over at shift
change; a rotating refresh token in an `httpOnly` cookie is the planned next step,
never in `localStorage`. The tenant claim means a token can never cross into
another restaurant, and the role claim is re-verified against the database, so a
demoted staff member loses admin rights on the next request rather than at token
expiry.

---

## 5. Repository layout

```
TableTap/
├── docker-compose.yml          # PostgreSQL 16 + FastAPI (reload) + Vite (HMR)
├── docker-compose.prod.yml     # PostgreSQL + FastAPI only, for one VPS
├── .env.example                # every variable, documented, dev-safe
├── .gitignore
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── seed.py                 # Himalayan Spice demo tenant (idempotent)
│   ├── create_tenant.py        # production bootstrap: one tenant + owner
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py              # async engine, reads DATABASE_URL
│   │   ├── script.py.mako
│   │   └── versions/           # committed migrations
│   └── app/
│       ├── main.py             # FastAPI app, CORS, /health
│       ├── db.py               # async engine, session factory, Base
│       ├── models.py           # strict tenant_id schema, Numeric NPR
│       ├── schemas.py          # Pydantic v2 response models
│       ├── api/
│       │   ├── deps.py         # JWT guards, tenant resolution
│       │   ├── auth.py         # login, /me
│       │   ├── public_menu.py  # /api/public/r/{slug}/context (gzip + ETag)
│       │   ├── orders.py       # place order, status transitions, SSE stream
│       │   ├── tables.py       # tables CRUD + SVG/PNG QR downloads
│       │   ├── billing.py      # bill, eSewa, Khalti, cash settlement
│       │   ├── staff_ops.py    # KDS feed, bills panel, stock board
│       │   ├── admin_menu.py   # menu/modifier CRUD, WebP uploads
│       │   └── admin.py        # team, settings, analytics, CSV
│       └── core/
│           ├── config.py       # pydantic-settings
│           ├── money.py        # Decimal NPR math, gateway units
│           ├── pricing.py      # server-side line and bill math
│           ├── security.py     # Argon2 + HS256 JWTs
│           ├── realtime.py     # in-process SSE broker
│           ├── payments.py     # eSewa / Khalti adapters
│           └── qr.py           # high-res SVG/PNG rendering
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── vite.config.ts          # PWA manifest, Workbox caching, API proxy
    ├── tailwind.config.js
    ├── index.html
    ├── public/icon.svg
    └── src/
        ├── main.tsx            # router + service-worker registration
        ├── App.tsx             # customer, /staff/:slug and /admin/:slug routes
        ├── lib/api.ts          # typed fetch client
        ├── lib/money.ts        # NPR display formatting
        ├── store/menu.ts       # Zustand store
        └── pages/
            ├── customer/       # menu, cart, session tracker, bill drawer
            ├── staff/          # login, KDS, tables, stock, bills
            └── admin/          # menu/modifier builder, team, settings, analytics
```

Still to come: `backend/app/services/` (payment orchestration beyond the routers)
and `backend/tests/` for the automated suite; today the security review is run
with the recipes in section 12.

---

## 6. Data model

Thirteen tables in the initial schema (plus `alembic_version`). Timestamps are
`timestamptz` in UTC; money is `Numeric(10, 2)` NPR.

| Table | Purpose | Key constraints |
| --- | --- | --- |
| `restaurants` | Tenant, currency, VAT/service charge, gateway credentials | `slug` unique; VAT and service charge 0–100 |
| `users` | Staff accounts, never customers (`ADMIN` / `STAFF`) | `(restaurant_id, email)` unique; index on role |
| `restaurant_tables` | Physical tables with an unguessable QR token | `(restaurant_id, table_number)` unique; `qr_token` unique |
| `menu_categories` | Menu sections, Nepali name, sort order | `(restaurant_id, name)` unique |
| `menu_items` | Dishes: `base_price_npr`, bilingual text, dietary tags and allergens (JSONB) | `base_price_npr >= 0`; index on `(restaurant_id, is_available)` |
| `modifier_groups` | Reusable `SINGLE`/`MULTI` choice groups (Spice Level, Add-ons) | `(restaurant_id, name)` unique |
| `modifier_options` | Choices with `price_delta_npr` and a default flag | `(group_id, name)` unique |
| `menu_item_modifier_groups` | Which groups apply to which dish | composite primary key |
| `table_sessions` | A dine-in seating or takeaway run — the bill's anchor | table required for `DINE_IN`, forbidden for `TAKEAWAY`; index on status |
| `orders` | Order header under a session, kitchen status, notes | `(restaurant_id, order_number)` unique |
| `order_items` | Frozen `item_snapshot` plus quantity | `quantity > 0` |
| `bills` | Server-computed subtotal, discount, service charge, VAT, grand total | one per session; all amounts non-negative |
| `payments` | One attempt per method/reference with the raw gateway response | `amount_npr > 0`; `gateway_ref` unique |

Order lifecycle, then billing:

```
PENDING ──accept──► ACCEPTED ──► PREPARING ──► READY ──► SERVED
   │                    │            │
   └──reject────────────┴────────────┴──► CANCELLED (reason + admin PIN)

bill: UNPAID ──initiate──► PENDING ──verified──► COMPLETED
                              └──timeout/failure──► FAILED
```

Notes:

- `order_items.item_snapshot` freezes the dish name (English and Nepali), base
  price, chosen spice, modifier names and paid deltas, dietary flags, allergen
  warnings, unit price and line total. Editing a menu price tomorrow cannot
  rewrite yesterday's bill.
- `bills` is the only place totals are authoritative. It is written once from the
  frozen snapshots, with `service_charge_npr` applied to the subtotal and
  `vat_npr` applied to the taxable base at the restaurant's rate.
- `bills.payment_method` / `gateway_ref` / `status` mirror the latest attempt so a
  cashier screen is one query; `payments` keeps every attempt, including failed
  ones, for reconciliation.
- `audit_logs` does **not** exist yet. Voids, discounts and refunds are specified
  to write an append-only record and will do so when that table lands — until
  then those actions are logged by the API with actor, tenant and entity id.
- `restaurants.pan_vat_number` is likewise not in the current schema; a VAT
  invoice needs it, so it must be added before bills are used as tax invoices.

---

## 7. Local setup

### Prerequisites

| Tool | Version | Check |
| --- | --- | --- |
| Docker + Compose | Docker 24+, Compose v2.24+ | `docker compose version` |
| Node.js | 20 LTS or 22 | `node -v` |
| Python | 3.12 (manual setup only) | `python3.12 -V` |
| PostgreSQL | 16 (manual setup only) | `psql --version` |

### Option A — Docker Compose (recommended)

```bash
git clone <your-repo-url> tabletap
cd tabletap
cp .env.example .env          # dev defaults; edit only if a port clashes

docker compose up -d --build  # first build ~2–4 min
docker compose logs -f backend
```

The backend container runs `alembic upgrade head` before starting uvicorn. Once
`/health` reports `"database": "ok"`, seed the demo tenant:

```bash
docker compose exec backend python seed.py
```

Open:

- Customer menu — the tokenised URL printed by the seed, e.g.
  `http://localhost:15174/r/himalayan-spice/t/04?k=<qr_token>` (a table link
  without `?k=` deliberately shows a scan prompt)
- Takeaway — <http://localhost:15174/r/himalayan-spice/takeaway>
- API docs — <http://localhost:18001/docs>
- Health — <http://localhost:18001/health>

Useful commands:

```bash
docker compose ps                                  # status + health
docker compose logs -f backend frontend            # tail both
docker compose exec backend alembic revision --autogenerate -m "add x"
docker compose exec backend alembic upgrade head
docker compose exec backend alembic downgrade -1
docker compose exec db psql -U tabletap -d tabletap   # SQL shell
docker compose down                                # stop, keep data
docker compose down -v                             # stop, wipe the database
```

> **Ports are bound to `127.0.0.1` deliberately.** The database is never exposed
> to the café Wi-Fi. If you need to test from a phone on the same network, use a
> tunnel (`cloudflared tunnel --url http://localhost:15174`) rather than changing
> the binding.

### Option B — manual setup

PostgreSQL:

```bash
createdb tabletap
# or: psql -c "CREATE USER tabletap WITH PASSWORD 'tabletap_dev_password';" \
#          -c "CREATE DATABASE tabletap OWNER tabletap;"
```

Backend:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export DATABASE_URL="postgresql+asyncpg://$(whoami)@localhost:5432/tabletap"
# or the dedicated user:
# export DATABASE_URL="postgresql+asyncpg://tabletap:tabletap_dev_password@localhost:5432/tabletap"

alembic upgrade head
python seed.py
# 18001 is the API port the rest of the dev setup expects (API_BASE_URL,
# BACKEND_CORS_ORIGINS and Vite's VITE_PROXY_TARGET default).
uvicorn app.main:app --reload --host 127.0.0.1 --port 18001
```

Settings are read from the process environment first, then `.env` in the current
directory or the repository root — so `cp .env.example .env` at the root works for
both setups. When you export `DATABASE_URL` by hand it wins over the file.

Frontend (second terminal):

```bash
cd frontend
npm ci
npm run dev        # http://localhost:15174
```

Vite proxies `/api` to `VITE_PROXY_TARGET` (default `http://localhost:18001`), so
the app works without CORS during development; the direct
`VITE_API_BASE_URL` is used when the two are served from different hosts. The
default already matches the `uvicorn --port 18001` above — if you start the
backend on a different port, export `VITE_PROXY_TARGET` and `VITE_API_BASE_URL`
with that port before `npm run dev`.

### Demo accounts

Created by `python seed.py`. **Development only — never seed production.**

| Email | Role | Password |
| --- | --- | --- |
| `admin@himalayanspice.test` | ADMIN | `Admin@123` |
| `staff@himalayanspice.test` | STAFF | `Staff@123` |

The demo tenant is `himalayan-spice` ("Himalayan Spice & Cafe", Lazimpat) with
tables `01`–`06`, four menu categories, twelve dishes priced in NPR with dietary
tags, and four modifier groups.

### Smoke test

```bash
curl -s http://localhost:18001/health | jq

# The table's QR token is the credential a real diner's phone carries.
TABLE_TOKEN=$(docker compose exec -T db psql -U tabletap -d tabletap -tAc \
  "select qr_token from restaurant_tables where table_number='01'" | tr -d '\r\n ')
curl -s "http://localhost:18001/api/public/r/himalayan-spice/context?mode=dine_in&table=$TABLE_TOKEN" \
  | jq '.restaurant.name, (.categories | length), .categories[0].items[0].base_price_npr'

# Staff login, then the table list (staff can read; only admins can create).
STAFF_TOKEN=$(curl -s -X POST http://localhost:18001/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"staff@himalayanspice.test","password":"Staff@123"}' | jq -r .access_token)
curl -s http://localhost:18001/api/staff/r/himalayan-spice/tables \
  -H "Authorization: Bearer $STAFF_TOKEN" | jq '.[].table_number'
```

Expected: `"database": "ok"`, four categories, a price of `"220.00"`, and table
numbers `01`–`06`. A `404` means the seed has not run; a `503` from `/health`
means the backend cannot reach PostgreSQL (check `DATABASE_URL` — inside Compose
the host is `db`, never `localhost`).

### Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `port is already allocated` | Local Postgres/FastAPI/Vite already running | Change `POSTGRES_PORT`, `BACKEND_PORT` or `FRONTEND_PORT` in `.env`, or stop the local service |
| Backend restarts: `connection refused ... db:5432` | Database not ready | `docker compose logs db`; the healthcheck should gate it |
| `password authentication failed` | `.env` changed after the volume was created | `docker compose down -v` (destroys data) or alter the role |
| `ModuleNotFoundError: app` | Running from the wrong directory | Run from `backend/`, or `docker compose exec backend …` |
| Menu loads but is stale | Service worker served the cached copy | DevTools → Application → Service Workers → Update, or hard reload |
| Dev server serves an old bundle | Service worker from a previous `preview` run | Unregister the SW for localhost, or clear site data |
| `alembic: command not found` | venv not activated | `source .venv/bin/activate` |
| Devanagari renders as boxes | Missing font on the client | Install Noto Sans Devanagari; the CSS stack falls back to it |

---

## 8. Environment variables

Copy `.env.example` to `.env`. Compose passes the file to the backend and its own
`${...}` substitutions; the frontend only receives `VITE_*` values.

### Application

| Variable | Default | Notes |
| --- | --- | --- |
| `ENV` | `development` | `production` enables strict checks and disables `/docs` |
| `APP_NAME` | `TableTap` | Shown in health and email templates |
| `SECRET_KEY` | dev placeholder | **Must** be 32+ random bytes in any shared environment; signing key for JWTs |
| `PUBLIC_BASE_URL` | `http://localhost:15174` | Used to build QR links |
| `API_BASE_URL` | `http://localhost:18001` | Used in seed output and callbacks |
| `BACKEND_PORT` | `18001` | Host port Compose publishes for the API |
| `FRONTEND_PORT` | `15174` | Host port Compose publishes for Vite |
| `PROD_BACKEND_PORT` | `8000` | Host port the production compose publishes for the API (Nginx proxy target) |
| `BACKEND_CORS_ORIGINS` | `http://localhost:15174,…` | Comma-separated exact origins; no wildcards in production |
| `LOG_LEVEL` | `INFO` | |

### Auth

| Variable | Default | Notes |
| --- | --- | --- |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Staff access token |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Rotating refresh token |
| `CUSTOMER_SESSION_EXPIRE_MINUTES` | `180` | Table session from a QR scan |

### Database

| Variable | Default | Notes |
| --- | --- | --- |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `tabletap` / `tabletap_dev_password` / `tabletap` | Compose initialises the container from these |
| `POSTGRES_PORT` | `55432` | Host port, bound to 127.0.0.1 |
| `DATABASE_URL` | `postgresql+asyncpg://…@db:5432/tabletap` | Must use the `postgresql+asyncpg` driver; `db` inside Compose, `localhost` outside |
| `DB_ECHO` | `false` | Log every SQL statement (noisy) |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | `10` / `20` | Keep `pool_size × workers` below PostgreSQL's `max_connections` |

### Payments

| Variable | Default | Notes |
| --- | --- | --- |
| `ESEWA_ENV` | `sandbox` | `sandbox` or `production` |
| `ESEWA_PRODUCT_CODE` | `EPAYTEST` | Live code comes from eSewa |
| `ESEWA_SECRET_KEY` | UAT key | Signs the request; server-side only |
| `ESEWA_FORM_URL` | `https://rc-epay.esewa.com.np/api/epay/main/v2/form` | Sandbox checkout form |
| `ESEWA_STATUS_URL` | `https://rc.esewa.com.np/api/epay/transaction/status/` | Sandbox verification endpoint |
| `KHALTI_ENV` | `sandbox` | |
| `KHALTI_BASE_URL` | `https://dev.khalti.com/api/v2` | Sandbox API base |
| `KHALTI_SECRET_KEY` | *(empty)* | From `test-admin.khalti.com` in sandbox |
| `KHALTI_PUBLIC_KEY` | *(empty)* | Only for client-side SDKs; not used by the web checkout |
| `PAYMENT_SUCCESS_URL` / `PAYMENT_FAILURE_URL` | `http://localhost:15174/payment/…` | Where the gateway returns the customer |
| `PAYMENT_TIMEOUT_SECONDS` | `900` | Abandon an initiated payment after 15 min |

### Tenancy

| Variable | Default | Notes |
| --- | --- | --- |
| `DEFAULT_TIMEZONE` | `Asia/Kathmandu` | UTC+05:45 |
| `DEFAULT_CURRENCY` | `NPR` | |
| `DEFAULT_VAT_PERCENT` | `13` | Applied to new tenants |

### Frontend

| Variable | Default | Notes |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:18001` | **Browser-facing**; baked into the bundle at build time |
| `VITE_APP_NAME` | `TableTap` | |
| `VITE_PROXY_TARGET` | `http://localhost:18001` | Dev-server proxy target (`http://backend:8000` in Compose) |

> Only `VITE_*` values reach the browser, and they are embedded in the built
> JavaScript — never put a secret behind a `VITE_` name. Gateway secrets are read
> by the backend from unprefixed variables.

**Production secrets** belong in your host's secret manager (or an untracked
`.env` on the server), never in the repository. Rotate `SECRET_KEY` on a schedule
and on any suspected leak; all sessions and QR links signed with it are
invalidated at once.

---

## 9. Database seeding

`python seed.py` (run from `/backend`, or
`docker compose exec backend python seed.py`) creates the demo tenant and is
**idempotent**: if `himalayan-spice` exists it prints the URLs and exits without
touching data.

What it creates:

- 1 restaurant: **Himalayan Spice & Cafe**, Lazimpat Road Kathmandu, NPR, VAT 13%,
  service charge 10%, eSewa product code `EPAYTEST`
- 6 tables numbered `01`–`06` with staff-facing labels (Ground Floor 1, Ground
  Floor 2, Window 3, Rooftop 4, Rooftop 5, Garden 6) and random `qr_token`s
- 2 staff accounts: one `ADMIN` (owner) and one `STAFF`
- 4 categories, 12 dishes with English **and** Nepali names and descriptions:
  Steam Chicken Momo, Jhol Chicken Momo, Vegan Vegetable Momo, Thakali Set,
  Chicken Sekuwa, Aloo Tama Bodi, Sel Roti with Aloo Achar, Buckwheat Pancake,
  Sugar-Free Millet Porridge, Lactose-Free Oat Cold Coffee, Masala Tea, Fresh
  Lemon Soda — each with dietary tags (`VEGAN`, `LACTOSE_FREE`, `LOW_SUGAR`,
  `DIABETIC_FRIENDLY`, `GLUTEN_FREE`, `NUT_FREE`, …) and allergen warnings
- 4 modifier groups: **Spice Level** (single-select, required: Mild / Medium /
  Hot / Extra Hot) and **Momo Add-ons**, **Coffee Upgrades**, **Porridge Add-ons**
  (multi-select, with paid deltas such as Extra Cheese +Rs 80, Lactose-Free Oat
  Milk +Rs 50, Extra Seeds +Rs 40, and free choices like No Onion +Rs 0)

Reset the demo data:

```bash
docker compose exec backend python - <<'PY'
import asyncio
from sqlalchemy import delete
from app.db import SessionLocal
from app.models import Restaurant

async def main():
    async with SessionLocal() as s:
        await s.execute(delete(Restaurant).where(Restaurant.slug == "himalayan-spice"))
        await s.commit()

asyncio.run(main())
PY
docker compose exec backend python seed.py
```

The cascade from `restaurants` removes that tenant's tables, users, menu,
modifier groups, sessions and bills. Sessions, orders and bills reference their
parent with `ON DELETE RESTRICT` in places, so a tenant with live financial rows
is archived or emptied deliberately rather than wiped by a single delete.

**Production seeding is a different job.** Do not run `seed.py` there. Use the
bootstrap CLI, which creates exactly one tenant and one owner and refuses to
overwrite an existing slug or email:

```bash
docker compose exec backend python create_tenant.py \
  --name "Himalayan Spice" --slug himalayan-spice \
  --admin-email owner@example.com --admin-password 'a long passphrase' \
  --address "Lazimpat, Kathmandu" --vat 13 --service-charge 10
```

It prints the staff and admin URLs but never the password. Add cooks and cashiers
from **Admin → Team** once the owner can sign in.

---

## 10. Testing eSewa and Khalti sandboxes

Both gateways are tested with published, shared sandbox credentials. They are
free, public and **must never be used for anything real** — every Nepali developer
has the same test wallet.

### 10.1 eSewa (ePay v2)

**Sandbox values** (from `developer.esewa.com.np/pages/Test-credentials`):

| Field | Sandbox value |
| --- | --- |
| eSewa ID | `9806800001` … `9806800005` |
| Password | `Nepal@123` |
| MPIN (app only) | `1122` |
| Token / OTP | `123456` |
| Merchant / product code | `EPAYTEST` |
| Secret key | `8gBm/:&EnhH.1/q` |
| Checkout form (POST) | `https://rc-epay.esewa.com.np/api/epay/main/v2/form` |
| Status check (GET) | `https://rc.esewa.com.np/api/epay/transaction/status/` |

eSewa's own docs list a second set of test IDs (`9711111111`–`9711111114`); if
login is rejected, try the other set before assuming a code problem.

**Flow**

1. Server creates a bill and a unique `transaction_uuid` (letters, digits,
   hyphens; the bill id is a safe base).
2. Server signs `signed_field_names`:
   ```
   message   = "total_amount=450.50,transaction_uuid=ord-1042-a1,product_code=EPAYTEST"
   signature = base64(HMAC_SHA256(ESEWA_SECRET_KEY, message))
   ```
   Field order matters and must match `signed_field_names` exactly.
3. Server renders an auto-submitting form to `ESEWA_FORM_URL` with `amount`,
   `tax_amount`, `product_service_charge`, `product_delivery_charge`,
   `total_amount`, `transaction_uuid`, `product_code`, `success_url`,
   `failure_url`, `signed_field_names`, `signature`.
4. Customer pays on eSewa and is redirected to `success_url` with a base64
   `data` parameter.
5. **Server verifies, always:** decode the response, check `status == "COMPLETE"`,
   check `total_amount` equals the bill's `grand_total_npr`, then call the status
   endpoint with `product_code`, `total_amount` and `transaction_uuid`. Only then
   mark the payment `COMPLETED`. A redirect is a claim; the status check is the
   evidence.
6. `failure_url` receives failed **and pending** transactions — the handler must
   re-check status rather than displaying "failed".

Amount format: rupees with two decimals (`"450.50"`), produced from the bill's
`Decimal` with `rupees_str()`. eSewa's own timeout is 15 minutes per login; if no
callback arrives within 5 minutes, poll the status endpoint.

### 10.2 Khalti (KPG-2 / ePayment)

**Sandbox access** is not a set of published keys — you create your own sandbox
merchant:

1. Sign up at `test-admin.khalti.com` (login OTP `987654`).
2. Copy the **"live secret key"** from that dashboard. It is called "live" even in
   sandbox; the `test_…` keys from old tutorials belong to the retired v1 API.
3. Use the test wallets to pay: Khalti ID `9800000000`–`9800000005`, MPIN `1111`,
   transaction OTP `987654`. E-banking and cards do **not** work in sandbox.

| Item | Sandbox | Production |
| --- | --- | --- |
| API base | `https://dev.khalti.com/api/v2` | `https://khalti.com/api/v2` |
| Initiate | `POST /epayment/initiate/` | same path |
| Lookup | `POST /epayment/lookup/` | same path |
| Checkout page | `https://test-pay.khalti.com/?pidx=…` | `https://pay.khalti.com/?pidx=…` |
| Auth header | `Authorization: Key <sandbox secret>` | `Authorization: Key <live secret>` |

**Flow**

```bash
curl -X POST https://dev.khalti.com/api/v2/epayment/initiate/ \
  -H "Authorization: Key $KHALTI_SECRET_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "return_url": "http://localhost:15174/payment/callback",
    "website_url": "http://localhost:15174",
    "amount": 45050,
    "purchase_order_id": "ord-1042",
    "purchase_order_name": "Himalayan Spice Table 04"
  }'
```

The response carries `pidx` and `payment_url`. Redirect the customer to
`payment_url`; on return, **POST `{pidx}` to `/epayment/lookup/`** and treat only
`status == "Completed"` as paid. Khalti's terms put the loss for unverified
fulfilment on the merchant, so lookup is mandatory, not defensive.

Note that Khalti's `amount` is in **paisa**, while TableTap stores NPR: convert
with `npr_to_paisa("450.50")` → `45050`. No float, no rounding surprise.

### 10.3 Test matrix (run for both gateways)

| Scenario | How | Expected |
| --- | --- | --- |
| Success | Pay with a test wallet | Payment `COMPLETED`, bill `COMPLETED`, session `CLOSED`, amount matches to the paisa |
| Customer cancels | Close the checkout page | Bill stays `UNPAID`; nothing marked `COMPLETED` |
| Failure callback | Force a failed attempt | Handler re-checks status; bill remains payable |
| Pending / abandoned | Start and never pay | Timeout job marks it `FAILED` after 15 min; bill stays `UNPAID` |
| Tampered amount | POST a modified amount to initiate | Server rejects: amount must equal `grand_total_npr` |
| Replayed callback | Re-submit a success payload | Idempotent: one `payments` row, one settled bill |
| Wrong tenant | Use restaurant A's key for B's bill | Rejected and logged |
| Lookup unavailable | Block the gateway host | Payment stays `PENDING`, never `COMPLETED`; retried by reconciliation |
| Refund | Refund a completed payment | Gateway refund against the original reference, negative adjustment recorded, audit trail entry |

The refund path needs a decision before billing ships: `payment_status` has no
`REFUNDED` label, so a refund is currently represented as a gateway refund plus a
linked negative adjustment, not a status change. A dedicated refunds table and
label are on the roadmap.

### 10.4 What must never happen

- Trusting a browser redirect, a query-string status, or a client-posted amount.
- Marking a payment successful without a gateway lookup for that exact reference.
- Logging the full gateway payload at `INFO` (it contains customer identifiers).
- Storing a gateway secret unencrypted at rest. Per-tenant keys currently live
  in `restaurants.esewa_secret_key` / `restaurants.khalti_secret_key` as text,
  are write-only through the API, and must be wrapped with a KMS or secret
  manager before a production launch.
- Shipping sandbox keys with `ESEWA_ENV=production`.

---

## 11. Operational SOPs

### 11.1 Restaurant onboarding

**Owner: onboarding lead. Target: 5 working days from signed agreement to first
live shift.**

| Day | Step | Done when |
| --- | --- | --- |
| 0 | Collect: restaurant name (English + Nepali), address, PAN/VAT number, phone, logo, menu (photos or PDF), tax preference (VAT-inclusive?), service charge %, wallet accounts | Intake form complete |
| 0 | Create tenant: slug (lowercase, immutable), branding, timezone `Asia/Kathmandu`, VAT settings | Admin can open `/r/{slug}` |
| 1 | Import menu: categories, items, English + Nepali names, NPR prices, dietary tags, allergens, modifier groups, photos resized | Every price matches the printed menu; owner signs off on a PDF |
| 1 | Create staff accounts: one `ADMIN` for the owner, one `STAFF` per employee. Never share a login | Each person logs in on their own phone |
| 2 | Create tables: numbers, labels. Generate the QR pack | Every table has exactly one QR; TA standee printed |
| 2 | Payment setup: enable cash/eSewa/Khalti, paste the merchant's own gateway credentials, run one NPR 10 live test per wallet | Test payment visible in the merchant's own dashboard |
| 3 | Staff training (45 min): accept an order, mark ready, close a bill, apply a discount with PIN, 86 an item | Each role completes one order end-to-end unaided |
| 4 | Pilot shift: 2 tables only, paper menu still available, onboarding lead on site | Zero orders lost; closing reconciliation within NPR 50 |
| 5 | Go live, full floor. Remove paper fallback after 3 clean shifts | Owner confirms close-out |

Handover items: admin URL, owner login, printed QR pack, one-page staff cheat
sheet in Nepali, support number, monthly invoice date.

### 11.2 QR generation and printing

**Rules**

- One QR per table. Never one QR per section, never a shared "order here" code —
  a table-bound number is what makes the kitchen ticket say `04`.
- URL shape: `/r/{slug}/t/{tableNumber}?k={qr_token}`. Keep the path short; every
  extra character makes the modules smaller at the same print size.
- **Error correction level H** (30% recovery) for table tents, which get greasy,
  scratched and laminated badly.
- **Quiet zone of 4 modules** on all sides, on a light background, never inverted
  (dark-on-light only — many Android scanners fail on inverted codes).
- Minimum printed size **3 × 3 cm** for a hand-held scan at 30 cm; 4 × 4 cm for
  standees viewed from a distance.
- Export **SVG or 300 DPI PNG**, never a screenshot. Send vector to the printer
  when possible.
- Matte laminate, not glossy: reflections defeat phone cameras under pendant
  lights.
- Include the restaurant name, table label and the words "Scan to order · अर्डर
  गर्न स्क्यान गर्नुहोस्" — people need to know what the square is for.

**Print run**

1. Admin → Tables → select all → Generate QR pack (PDF, A6 per table, plus an A5
   takeaway standee).
2. Test-scan **three** codes with two phones in the actual lighting before
   laminating; check the URL shows the right table number.
3. Laminate, attach to the table (not the wall behind it), and photograph the
   finished table for the onboarding record.
4. Keep one spare set at the counter. A damaged code is replaced same-day.

**Rotation and misuse**

- Rotate a table's `qr_token` when a staff member with access leaves, when a QR
  PDF is shared outside the restaurant, or if a table reports orders it did not
  place. Rotation invalidates every printed copy of that table; reprint that one
  card.
- Never expose the QR pack download publicly — it is an admin-only export and is
  audit-logged.
- A customer can order only for the table in their session. If someone photographs
  a QR and orders from home, the order still lands on that table; staff reject it
  as `wrong_table` — this is why the kitchen confirms before preparing.

### 11.3 Kitchen workflow

**Screens:** Kitchen Display (KDS) on a tablet or a cheap TV, plus an optional
thermal printer for a paper KOT as backup.

**Ticket lifecycle and targets**

| State | Trigger | Target time | Who |
| --- | --- | --- | --- |
| `PENDING` | Customer submits | — | — |
| `ACCEPTED` | Staff taps Accept | ≤ 60 s in service | Floor or kitchen |
| `PREPARING` | First item started | — | Kitchen |
| `READY` | All items plated | momos ≤ 15 min, mains ≤ 25 min | Kitchen |
| `SERVED` | Runner delivers | ≤ 3 min after ready | Floor |
| `CANCELLED` | Rejected or voided | — | Admin PIN |

**Rules**

- The KDS shows one card per order: table number, item count, elapsed time,
  special notes, and a colour that turns amber at 10 minutes and red at 20.
- **Accept or reject within 60 seconds.** An unaccepted order is the single biggest
  source of customer complaints; the floor lead owns this number.
- Reject with a reason (`item_unavailable`, `kitchen_closed`, `wrong_table`,
  `duplicate`) — never silently.
- **86-ing:** kitchen marks an item unavailable the moment it runs out; the
  customer menu hides it on the next load (cache is `NetworkFirst`, so within
  seconds on a live connection). Un-86 at the start of the next service, not
  mid-service.
- **Voids after acceptance** need an admin PIN and a reason; the item is struck
  through, not deleted, so the KOT trail survives.
- Tickets print only after `accepted`, so the printer never fills with rejected
  orders. If the printer is offline, the KDS is authoritative; a paper ticket is
  a convenience, not the record.
- Rush mode (Friday/Saturday 7–9 p.m.): KDS sorted oldest-first, no animations, no
  sound except new-order chime.

### 11.4 Daily reconciliation

**Owner: cashier, verified by manager. Run at close, after the last table is
closed.**

**Step 1 — close the floor**

- Every table session is `CLOSED` (or `PAID`), including takeaway sessions.
- No order left in `PENDING`, `ACCEPTED`, `PREPARING` or `READY`. Anything still
  open is either served-and-paid or cancelled with a reason.
- All 86 flags cleared for tomorrow.

**Step 2 — count cash**

```
expected_cash = Σ CASH_COUNTER payments (COMPLETED) − Σ cash refunds   [business day]
variance      = counted_cash − expected_cash − opening_float
```

- Variance within **±NPR 50**: record and close.
- NPR 50–500: the admin reviews the order list line by line before closing.
- Above NPR 500: do not close; escalate to the owner, keep the drawer untouched,
  and check for an unrecorded payment or a wrong-method entry.

**Step 3 — match digital money**

For each gateway, compare three numbers for the business date:

| Number | Source |
| --- | --- |
| Recorded | `payments` where `method` is `ESEWA`/`KHALTI` and `status = COMPLETED` |
| Gateway | Merchant dashboard / settlement report for the same date |
| Bills | `bills.grand_total_npr` where `status = COMPLETED` and that method was used |

They must agree to the paisa. Common causes of a mismatch, in order of
likelihood: a payment verified twice, a payment marked success without lookup, a
refund recorded but not settled, or a settlement that crosses midnight (a 23:58
payment settles in the next batch — check the gateway's timestamp before
panicking).

Settlement timing is per your merchant agreement; verify the T+n schedule in each
dashboard and never assume same-day money.

**Step 4 — produce the day report**

- Gross sales, discounts, voids, refunds, net sales
- VAT collected (13%, shown separately on every bill)
- Service charge collected (if enabled)
- Split by channel: dine-in vs takeaway
- Split by method: `CASH_COUNTER` / `ESEWA` / `KHALTI`
- Top 10 items, average ticket, table turns
- Export CSV for the accountant; the report is idempotent per Kathmandu business day

**Step 5 — handover**

- Cash bag sealed with the counted amount and the day's Z-report.
- Next-day float issued and recorded.
- Any incident (gateway down, printer failure, void above cap) written in the
  shift log with the order numbers involved.

**Weekly:** review void and discount trends per staff member; a rising void rate is
either a training gap or a leak. **Monthly:** reconcile platform totals against
bank settlement and file VAT per the restaurant's schedule.

### 11.5 Incident runbook

| Incident | Immediate action | Fallback |
| --- | --- | --- |
| Internet down | Confirm with a phone on mobile data | Cash-only mode: staff take orders on the KDS if it is on the same LAN, otherwise paper pads; enter orders when the link returns, assigned to the correct business day |
| Payment gateway down | Check the gateway status page | Disable that method in settings; cash and the other wallet stay available |
| Kitchen printer offline | KDS is authoritative | Reprint from the order card; no order is lost |
| Wrong table on a ticket | Reject with `wrong_table` | Reprint that table's QR; check for a swapped tent card |
| Duplicate order | Check the client's idempotency key (with the ordering endpoint) — a retry should have returned the original | Cancel the duplicate with reason `duplicate`, no charge |
| Price wrong on the menu | Fix in admin, which audit-logs the change | Honour the displayed price for orders already placed; the snapshot protects the bill |
| Staff phone lost mid-shift | Disable the account; sessions end at token expiry (≤ 15 min) | Issue a new account, not a shared login |
| Suspected data leak | Rotate `SECRET_KEY` (kills all sessions), rotate gateway keys, review the audit trail | Notify affected tenants per the privacy policy |

---

## 12. Testing and QA

No automated test suite is committed yet. The recipes below were run against the
seeded stack as a 48-check review (tenant isolation, price tampering, eSewa/Khalti
replay and concurrency) and can be repeated on any environment. They assume
`jq`, a seeded database, and the Compose stack on `localhost:18001`.

### 12.1 Security review recipes

Set up tokens and a disposable second tenant:

```bash
export BASE=http://localhost:18001
login() {
  curl -s -X POST "$BASE/api/auth/login" -H 'content-type: application/json' \
    -d "{\"email\":\"$1\",\"password\":\"$2\",\"restaurant_slug\":\"$3\"}" \
    | jq -r .access_token
}
A=$(login admin@himalayanspice.test 'Admin@123' himalayan-spice)

docker compose exec backend python create_tenant.py \
  --name "Tenant B" --slug tenant-b \
  --admin-email owner@tenant-b.test --admin-password 'TenantB@12345'
B=$(login owner@tenant-b.test 'TenantB@12345' tenant-b)
```

Create one dine-in-independent order and bill for each tenant (takeaway needs no
QR token, so the recipe is deterministic):

```bash
first_item() {  # first available dish with no required modifier group
  curl -s "$BASE/api/public/r/$1/context?mode=takeaway" \
    | jq -r '[.categories[].items[]
              | select(([.modifier_groups[]? | select(.is_required)] | length) == 0)][0].id'
}
order() {  # slug, item id
  curl -s -X POST "$BASE/api/public/r/$1/orders" -H 'content-type: application/json' \
    -d "{\"mode\":\"takeaway\",\"items\":[{\"menu_item_id\":\"$2\",\"quantity\":1}]}"
}

A_ITEM=$(first_item himalayan-spice)
A_ORDER=$(order himalayan-spice "$A_ITEM")
A_ORDER_ID=$(echo "$A_ORDER" | jq -r .id)
A_SESSION=$(echo "$A_ORDER" | jq -r .session_id)
A_BILL=$(curl -s -X POST "$BASE/api/public/sessions/$A_SESSION/bill" | jq -r .id)

# Tenant B has no menu yet: create a category, a dish, then an order/bill.
B_CAT=$(curl -s -X POST "$BASE/api/admin/r/tenant-b/categories" \
  -H "Authorization: Bearer $B" -H 'content-type: application/json' \
  -d '{"name":"Review"}' | jq -r .id)
B_ITEM=$(curl -s -X POST "$BASE/api/admin/r/tenant-b/items" \
  -H "Authorization: Bearer $B" -H 'content-type: application/json' \
  -d "{\"category_id\":\"$B_CAT\",\"name\":\"B dish\",\"base_price_npr\":\"100.00\"}" \
  | jq -r .id)
B_ORDER=$(order tenant-b "$B_ITEM")
B_ORDER_ID=$(echo "$B_ORDER" | jq -r .id)
B_SESSION=$(echo "$B_ORDER" | jq -r .session_id)
B_BILL=$(curl -s -X POST "$BASE/api/public/sessions/$B_SESSION/bill" | jq -r .id)
```

**Tenant isolation.** The response must be `403` for a slug that belongs to
another tenant and `404` for another tenant's row id. Nothing is mutated.

```bash
code() { curl -s -o /dev/null -w '%{http_code}\n' "$@"; }

code -H "Authorization: Bearer $B" "$BASE/api/staff/r/himalayan-spice/tables"        # 403
code -H "Authorization: Bearer $B" "$BASE/api/staff/r/himalayan-spice/orders"        # 403
code -X PATCH -H "Authorization: Bearer $B" -H 'content-type: application/json' \
  -d '{"status":"ACCEPTED"}' "$BASE/api/staff/orders/$A_ORDER_ID/status"             # 404
code -X POST -H "Authorization: Bearer $B" "$BASE/api/staff/bills/$A_BILL/cash"       # 404
code -H "Authorization: Bearer $B" "$BASE/api/admin/r/himalayan-spice/menu"           # 403
code -H "Authorization: Bearer $B" "$BASE/api/admin/r/himalayan-spice/analytics"      # 403
code -H "Authorization: Bearer $B" "$BASE/api/admin/r/himalayan-spice/staff"          # 403

code -H "Authorization: Bearer $A" "$BASE/api/staff/r/tenant-b/tables"                # 403
code -X PATCH -H "Authorization: Bearer $A" -H 'content-type: application/json' \
  -d '{"status":"ACCEPTED"}' "$BASE/api/staff/orders/$B_ORDER_ID/status"             # 404
code -X POST -H "Authorization: Bearer $A" "$BASE/api/staff/bills/$B_BILL/cash"       # 404
code -H "Authorization: Bearer $A" "$BASE/api/admin/r/tenant-b/analytics"             # 403
code -X PATCH -H "Authorization: Bearer $A" -H 'content-type: application/json' \
  -d '{"base_price_npr":"0.01"}' "$BASE/api/admin/items/$B_ITEM"                     # 404
```

A token can still act on its own tenant: `PATCH /api/staff/orders/$B_ORDER_ID/status`
with `$B` returns `200`.

**Price tampering.** Prices, totals and restaurant ids are not part of the order
schema (`extra="forbid"`), and modifiers must belong to the item and tenant.

```bash
code -X POST "$BASE/api/public/r/himalayan-spice/orders" \
  -H 'content-type: application/json' \
  -d "{\"mode\":\"takeaway\",\"items\":[{\"menu_item_id\":\"$A_ITEM\",\"quantity\":1}],\"subtotal_npr\":\"1.00\"}"  # 422

code -X POST "$BASE/api/public/r/himalayan-spice/orders" \
  -H 'content-type: application/json' \
  -d "{\"mode\":\"takeaway\",\"items\":[{\"menu_item_id\":\"$A_ITEM\",\"quantity\":1,\"unit_price_npr\":\"1.00\",\"line_total_npr\":\"1.00\"}]}"  # 422

FAKE=$(python3 -c 'import uuid; print(uuid.uuid4())')
code -X POST "$BASE/api/public/r/himalayan-spice/orders" \
  -H 'content-type: application/json' \
  -d "{\"mode\":\"takeaway\",\"items\":[{\"menu_item_id\":\"$A_ITEM\",\"quantity\":1,\"modifier_option_ids\":[\"$FAKE\"]}]}"  # 400

# Another tenant's dish is not orderable, even with a valid id.
code -X POST "$BASE/api/public/r/himalayan-spice/orders" \
  -H 'content-type: application/json' \
  -d "{\"mode\":\"takeaway\",\"items\":[{\"menu_item_id\":\"$B_ITEM\",\"quantity\":1}]}"  # 400
```

The legitimately created order proves the total comes from the database:

```bash
echo "$A_ORDER" | jq '{subtotal_npr, unit: .items[0].item_snapshot.unit_price_npr}'
curl -s "$BASE/api/public/r/himalayan-spice/context?mode=takeaway" \
  | jq --arg id "$A_ITEM" '.categories[].items[] | select(.id == $id) | .base_price_npr'
# subtotal_npr == base price for quantity 1
```

**eSewa.** Initiate, inspect the signed form, then prove that a forged callback
is rejected before any gateway lookup:

```bash
INIT=$(curl -s -X POST "$BASE/api/public/bills/$A_BILL/esewa/initiate")
echo "$INIT" | jq '{transaction_uuid, total_amount_npr, fields: (.fields | {amount, tax_amount, product_service_charge, total_amount})}'
TXN=$(echo "$INIT" | jq -r .transaction_uuid)
TOTAL=$(echo "$INIT" | jq -r .total_amount_npr)

FORGED=$(python3 - <<'PY'
import base64, json
payload = {"transaction_code": "000000", "status": "COMPLETE",
           "total_amount": "1.00", "transaction_uuid": "forged",
           "product_code": "EPAYTEST"}
payload["signed_field_names"] = ",".join(payload)
payload["signature"] = "AAAA"
print(base64.b64encode(json.dumps(payload).encode()).decode())
PY
)
code -X POST "$BASE/api/public/bills/$A_BILL/esewa/verify" \
  -H 'content-type: application/json' -d "{\"data\":\"$FORGED\"}"        # 400

code -X POST "$BASE/api/public/bills/$A_BILL/esewa/verify" \
  -H 'content-type: application/json' \
  -d "{\"transaction_uuid\":\"$TXN\",\"total_amount\":\"1.00\"}"       # 400 amount mismatch
```

A callback signed with the tenant secret but an unknown reference returns `404`.
The success redirect is never sufficient: only the server-to-server status call
can mark the bill paid.

**Replay and concurrency.** Five simultaneous cash taps must record exactly one
payment; the replay is a `409`, and a later eSewa confirmation returns the same
paid bill instead of charging twice:

```bash
seq 5 | xargs -P5 -I{} curl -s -o /dev/null -w '%{http_code}\n' \
  -X POST "$BASE/api/staff/bills/$A_BILL/cash" -H "Authorization: Bearer $A" \
  | sort | uniq -c
#       1 200
#       4 409

code -X POST "$BASE/api/staff/bills/$A_BILL/cash" -H "Authorization: Bearer $A"   # 409
code -X POST "$BASE/api/public/bills/$A_BILL/esewa/verify" \
  -H 'content-type: application/json' \
  -d "{\"transaction_uuid\":\"$TXN\",\"total_amount\":\"$TOTAL\"}"      # 200, COMPLETED

docker compose exec -T db psql -U tabletap -d tabletap -c \
  "select method, status, count(*) from payments where bill_id='$A_BILL' group by 1,2;"
# CASH_COUNTER | COMPLETED | 1
# ESEWA        | FAILED    | 1
```

**Khalti.** An unknown `pidx`, including another bill's `pidx`, is a `404` and no
gateway call is made. A lookup that returns `Pending`, `Expired`, `User canceled`
or `Refunded` responds `400`, and a cancelled/expired attempt is marked `FAILED`
with the bill returned to `UNPAID`; only `Completed` plus an exact paisa amount
settles the bill. Repeat a completed lookup and the endpoint returns the paid
bill (`200`).

```bash
code -X POST "$BASE/api/public/bills/$A_BILL/khalti/lookup" \
  -H 'content-type: application/json' -d '{"pidx":"does-not-exist"}'         # 404
```

**Cleanup.** Remove the review tenant and the A fixture rows:

```bash
docker compose exec -T db psql -U tabletap -d tabletap <<SQL
delete from payments where bill_id in (select id from bills where session_id='$A_SESSION');
delete from bills where session_id='$A_SESSION';
delete from order_items where order_id in (select id from orders where session_id='$A_SESSION');
delete from orders where session_id='$A_SESSION';
delete from table_sessions where id='$A_SESSION';
delete from restaurants where slug='tenant-b';
SQL
```

### 12.2 Planned automated suite

**Unit (fast, no I/O)**

- `core/money.py`: half-up rounding, service charge then 13% VAT composition,
  paisa/rupee gateway conversion, lakh grouping, negative/zero edge cases.
- Permission matrix: every role × every capability, asserted from a table so the
  code and the docs cannot drift.
- Signature generation for eSewa (known vector: `total_amount=100,
  transaction_uuid=11-201-13, product_code=EPAYTEST` → the documented base64 HMAC).

**Integration (PostgreSQL, transactional rollback)**

- Tenant isolation: every endpoint with tenant A's token against tenant B's
  resource returns 404 and mutates nothing.
- Bill math from frozen snapshots: line totals, discounts, 10% service charge,
  13% VAT, rounding on a 10-item bill.
- Idempotency: the same key twice returns one order (once the ordering endpoint
  exists).
- Payment verification: success only after lookup; amount mismatch rejected;
  replayed callback is a no-op.

**End-to-end (Playwright, both viewports)**

- Scan → menu → customise → order → kitchen accept → ready → bill → pay (sandbox)
  → completed.
- Offline: load the menu, go offline, reload, menu still renders, order queues,
  reconnect delivers exactly one order.
- Takeaway: order without a table, correct ticket label.

**Load**

- 50 restaurants × 40 concurrent diners on the public menu endpoint; measure p95.
- 20 KDS clients on one SSE stream per tenant; verify heartbeat and reconnect.
- Reconciliation query on 100k orders for one tenant: must stay under 2 s using
  the `(restaurant_id, created_at)` and `(restaurant_id, status)` indexes.

---

## 13. Security, privacy and compliance

- **Passwords:** Argon2id via `pwdlib`, per-password salt, never logged, minimum
  10 characters at bootstrap. There is no staff PIN login yet; if one is added it
  must be hashed the same way and rate-limited before it ships.
- **Transport:** TLS everywhere in production with HSTS set at the proxy
  (§14.6), no mixed content — the PWA refuses to install otherwise. The staff
  JWT lives in `sessionStorage`, not a cookie, so there is no ambient credential
  to ride a CSRF request and closing the tab ends the session. There is no
  refresh token yet: a session lasts 15 minutes and then asks for the password
  again.
- **Authorisation:** every staff route depends on `require_staff` (or
  `require_admin`), and every query is tenant-scoped. A route without a guard
  fails review.
- **Input:** Pydantic v2 models on every endpoint; SQL through bound parameters
  only; JSONB payloads size-limited.
- **Uploads:** images re-encoded server-side (this also strips EXIF, which can
  carry GPS coordinates of the restaurant's kitchen).
- **Rate limiting:** 🚧 **planned, not built** (see the status table). The target
  is per IP, per table session and per staff account, stricter on auth and order
  submission. Until then the proxy is the only throttle — put fail2ban or a CDN
  in front if the host is exposed to the open internet.
- **Audit:** voids, refunds, discounts above cap, price edits, QR regeneration and
  role changes must be append-only; the `audit_logs` table is not built yet, so
  those actions are API-logged in the meantime.
- **Secrets:** environment/secret manager only. Per-tenant gateway keys are
  stored in the database, never returned by an API response, and still need KMS
  envelope encryption before production; logs redact tokens, PANs and phones.
- **PII:** we store a customer name and phone only when the diner provides them
  (needed for takeaway). Retention is 90 days for order PII, then anonymised;
  financial records are kept per the restaurant's statutory requirement.
- **Nepal specifics:** a usable VAT invoice needs the seller's PAN/VAT number, a
  sequential bill number and a separately stated VAT amount. The schema stores the
  VAT amount and bill sequence today but **not** the PAN — add
  `restaurants.pan_vat_number` and a per-tenant bill sequence before issuing bills
  as tax invoices. IRD CBMS integration (real-time invoice reporting above the
  threshold) is a planned adapter, not a current feature; confirm the obligation
  with the restaurant's accountant. Customer data handling follows the Privacy Act
  2075 (2017) principles: purpose limitation, consent for marketing, and a
  deletion path.
- **Backups:** nightly `pg_dump` plus a tar of the media volume (§14.8), copied
  off-host, and the documented restore drill run quarterly. A backup that has
  never been restored is a hope, not a backup.

---

## 14. Deployment and operations

The target is a **single low-cost VPS**: one Ubuntu host runs PostgreSQL and the
FastAPI app in Docker Compose, while Nginx serves the built PWA and terminates
TLS with a Let's Encrypt certificate. Everything below is copy-pasteable for
that shape of deployment; §14.11 covers what changes when it outgrows one box.

### 14.1 Topology and cost

```
                        Internet
                           │  443 (TLS, Let's Encrypt)
                  ┌────────▼────────┐
                  │      Nginx      │  serves /var/www/tabletap (built PWA)
                  │      (host)     │  proxies /api/ and /media/ → 127.0.0.1:8000
                  └────────┬────────┘
                           │  loopback only
                ┌──────────▼───────────┐        ┌───────────────────────┐
                │  backend (uvicorn×1) │───────▶│  PostgreSQL 16        │
                │  Docker, media vol.  │        │  Docker, pgdata vol.  │
                └──────────────────────┘        └───────────────────────┘
```

- **2 vCPU / 4 GB RAM / 40 GB SSD** (roughly NPR 1,500–2,500 a month from a
  Nepali or regional provider) comfortably serves a few dozen restaurants.
  1 vCPU / 2 GB works for a single busy restaurant **with swap** (§14.2): the
  first image build and `pg_dump` are the memory spikes.
- Only **22, 80, 443** are open. `docker-compose.prod.yml` publishes the API on
  `127.0.0.1:${BACKEND_PORT}` and gives PostgreSQL no published port at all.
- **Exactly one API container, one uvicorn worker.** The SSE broker is
  in-process, so two workers would split the live KDS stream between them and
  each staff screen would see only part of the traffic. Scale out only after the
  Redis fan-out in the roadmap exists.
- Dish photos live on the `media` Docker volume (`tabletap_media`) and are served
  by FastAPI at `/media/...`. That is fine at this size; move to S3-compatible
  storage before running a second API instance.
- `/docs`, `/redoc` and `/openapi.json` return **404** when `ENV=production`, so
  the public surface is only the documented routes.
- Migrations run on every backend start (`alembic upgrade head`), which is safe
  because they are additive and the container restarts alone.

### 14.2 Server setup (Ubuntu 24.04)

```bash
# As a sudo-capable user on a fresh host.
sudo apt update && sudo apt upgrade -y
sudo apt install -y ca-certificates curl git nginx ufw

# Docker Engine + Compose plugin from Docker's own repository.
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER" && newgrp docker

sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw --force enable

# 2 GB of RAM or less? Add swap before the first image build.
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Point `order.example.com` (an `A` record, plus `AAAA` if the host has IPv6) at
this server **before** running Certbot — issuance fails while DNS still resolves
elsewhere. A short TTL for the first hour avoids waiting out a stale record.

```bash
sudo mkdir -p /srv/tabletap /var/www/tabletap
sudo chown "$USER" /srv/tabletap /var/www/tabletap
git clone <your-repo-url> /srv/tabletap && cd /srv/tabletap
```

### 14.3 Configuration and first start

```bash
cd /srv/tabletap
cp .env.example .env
chmod 600 .env                                    # JWT key + gateway secrets
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # → SECRET_KEY
```

`docker-compose.prod.yml` **refuses to start** when `POSTGRES_PASSWORD` is
missing, which is deliberate: a default password in production is a breach
waiting for a port scan. Values that must differ from the template:

| Variable | Production value |
| --- | --- |
| `ENV` | `production` — disables `/docs`, `/redoc`, `/openapi.json` |
| `SECRET_KEY` | 48+ random bytes, unique to this deployment |
| `POSTGRES_PASSWORD` | long random string; the API container gets the same value |
| `PUBLIC_BASE_URL` | `https://order.example.com` — printed QR codes and cards point here |
| `API_BASE_URL` | `https://order.example.com` |
| `BACKEND_CORS_ORIGINS` | `https://order.example.com` — no wildcard, no localhost |
| `PAYMENT_SUCCESS_URL` | `https://order.example.com/payment/success` |
| `PAYMENT_FAILURE_URL` | `https://order.example.com/payment/failure` |
| `ESEWA_ENV`, `ESEWA_PRODUCT_CODE`, `ESEWA_SECRET_KEY`, `ESEWA_FORM_URL`, `ESEWA_STATUS_URL` | live merchant values from eSewa (`https://epay.esewa.com.np/api/epay/main/v2/form`, `https://esewa.com.np/api/epay/transaction/status/`). The template's `EPAYTEST` pair is shared sandbox data and the API does **not** reject it, so check this row by hand. |
| `KHALTI_ENV`, `KHALTI_BASE_URL`, `KHALTI_SECRET_KEY` | live values from Khalti; `https://khalti.com/api/v2` for production |
| `PROD_BACKEND_PORT` | `8000` (published on loopback only) |
| `LOG_LEVEL` | `INFO` |

A tenant can override the gateway keys in **Admin → Settings**; those per-tenant
values live in the database and are never returned by an API response.

Start the stack and watch it come up:

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps                         # db healthy, backend healthy
curl -fsS http://127.0.0.1:8000/health                               # {"status":"ok","database":"ok",...}
docker compose -f docker-compose.prod.yml logs --tail=50 backend     # "Starting TableTap in production mode"
```

Create the first tenant and its owner. **Never run `seed.py` in production**: it
writes demo dishes and known demo passwords.

```bash
docker compose -f docker-compose.prod.yml exec backend python create_tenant.py \
  --name "Himalayan Spice" --slug himalayan-spice \
  --admin-email owner@example.com --admin-password 'a long passphrase' \
  --address "Lazimpat, Kathmandu" --phone "+977-1-4444444" \
  --vat 13 --service-charge 10
```

It prints the staff and admin URLs (never the password), and exits non-zero
without touching anything if the slug or the owner email already exists, so a
retried deploy cannot silently reset an owner's password. The owner email is
global: one login belongs to exactly one restaurant, and sign-in needs no tenant
selector. The bootstrap also provisions an initial `1M` SaaS term (override with
`--plan-code 3M`, `6M` or `1Y`), so the tenant can take orders immediately;
extend or suspend it from the Superadmin API. Add cooks and cashiers from
**Admin → Team** once the owner can sign in.

### 14.4 Build and publish the frontend

`VITE_API_BASE_URL` is baked into the bundle at build time, and the app prefixes
every request with it. Build with the **public origin** (not `localhost`) so the
browser talks to the same host Nginx serves; that keeps everything same-origin
and leaves CORS out of the hot path.

```bash
cd /srv/tabletap
# node is only needed for the build; the host itself does not run Node.
docker run --rm -v "$PWD/frontend":/app -w /app node:22-bookworm-slim \
  sh -c "npm ci && VITE_API_BASE_URL=https://order.example.com npm run build"

ls frontend/dist/                       # index.html, assets/, sw.js, manifest.webmanifest
sudo rsync -a --delete frontend/dist/ /var/www/tabletap/
sudo chown -R www-data:www-data /var/www/tabletap
```

`npm ci` needs `frontend/package-lock.json`, which is committed — do not swap it
for `npm install` in the release path, or two builds of the same tag can ship
different dependency trees. Rebuild the frontend whenever the API origin or any
`VITE_*` value changes; the bundle cannot read `.env` at runtime.

### 14.5 Nginx vhost

```nginx
# /etc/nginx/sites-available/tabletap
server {
    listen 80;
    listen [::]:80;
    server_name order.example.com;

    root /var/www/tabletap;
    index index.html;
    client_max_body_size 10m;              # dish photos, not 1 MB

    # Live KDS stream: server-sent events must not be buffered or timed out.
    # The API also sends X-Accel-Buffering: no; both are cheap insurance.
    location ~ ^/api/staff/r/[^/]+/stream$ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_buffering off;
        proxy_cache off;
        gzip off;
        proxy_read_timeout 1h;             # heartbeat is 15 s; 1h allows a whole service
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60s;
    }

    # Dish photos, served by FastAPI out of the media volume.
    location /media/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    # Vite emits content-hashed filenames under /assets/, so they never change.
    location /assets/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
        try_files $uri =404;
    }

    # The service worker and the shell must revalidate, or a client can pin an
    # old build and keep talking to a retired API shape.
    location = /sw.js               { add_header Cache-Control "no-cache"; }
    location = /registerSW.js       { add_header Cache-Control "no-cache"; }
    location = /manifest.webmanifest { add_header Cache-Control "no-cache"; }
    location = /index.html          { add_header Cache-Control "no-cache"; }

    # React Router owns /staff/*, /admin/*, /payment/*, /r/* — always the shell.
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/tabletap /etc/nginx/sites-enabled/tabletap
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
curl -fsSI http://order.example.com/ | head -1        # HTTP/1.1 200 OK
```

### 14.6 TLS with Let's Encrypt

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d order.example.com --redirect \
  -m ops@example.com --agree-tos --no-eff-email
sudo certbot renew --dry-run
systemctl list-timers | grep certbot      # renews twice a day, well before expiry
```

Certbot rewrites the vhost to listen on 443 and redirect 80 → 443. Add HSTS to
the TLS server block it created (only after the certificate works, or a botched
attempt locks browsers out for a year):

```nginx
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

```bash
sudo nginx -t && sudo systemctl reload nginx
```

The certificate covers the API too, because the API is reached through the same
origin (`/api/...`). No second hostname, no CORS exception, no mixed content for
the PWA to reject.

### 14.7 Smoke test after every deploy

```bash
BASE=https://order.example.com

curl -fsS  "$BASE/health"                                   # {"status":"ok","database":"ok"}
curl -fsS  "$BASE/api/public/r/himalayan-spice/context" | head -c 200
curl -s -o /dev/null -w '%{http_code}\n' "$BASE/docs"        # 404 in production
curl -fsSI "$BASE/" | head -1                               # 200, text/html
curl -fsSI "$BASE/sw.js" | grep -i cache-control            # no-cache

# The live stream must stay open and emit event: ready, then : ping every 15 s.
TOKEN=$(curl -s -X POST "$BASE/api/auth/login" -H 'content-type: application/json' \
  -d '{"email":"owner@example.com","password":"a long passphrase","restaurant_slug":"himalayan-spice"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
curl -N -H "Authorization: Bearer $TOKEN" "$BASE/api/staff/r/himalayan-spice/stream"
```

Then do one real order from a phone on mobile data: scan the QR on a printed
card, order, watch it appear on the KDS without a refresh, settle it as cash, and
open the bill again to confirm the replay is a no-op. Sandbox-style checks for
both gateways are in §10.

### 14.8 Backups and restore

PostgreSQL and the media volume are two separate backups; restoring one without
the other leaves dishes pointing at missing photos.

```bash
sudo mkdir -p /var/backups/tabletap && sudo chown "$USER" /var/backups/tabletap

cat > /srv/tabletap/backup.sh <<'SH'
#!/usr/bin/env bash
set -euo pipefail
cd /srv/tabletap
STAMP=$(date +%F-%H%M)
OUT=/var/backups/tabletap

# Logical dump: restorable into a different PostgreSQL major version.
docker compose -f docker-compose.prod.yml exec -T db \
  pg_dump -U tabletap -d tabletap --format=custom > "$OUT/db-$STAMP.dump"

# Uploaded dish photos (compose project `tabletap`, volume `media`).
docker run --rm -v tabletap_media:/media -v "$OUT":/backup alpine \
  tar czf "/backup/media-$STAMP.tar.gz" -C /media .

find "$OUT" -name '*.dump'   -mtime +14 -delete
find "$OUT" -name '*.tar.gz' -mtime +14 -delete
SH
chmod +x /srv/tabletap/backup.sh
/srv/tabletap/backup.sh && ls -lh /var/backups/tabletap       # run it once by hand

# Nightly at 03:17, plus an off-host copy: a backup on the same disk is not a backup.
( crontab -l 2>/dev/null; echo '17 3 * * * /srv/tabletap/backup.sh >> /var/log/tabletap-backup.log 2>&1' ) | crontab -
# rclone sync /var/backups/tabletap remote:tabletap-backups   (or scp to another host)
```

Confirm the volume name on this host before trusting the script:
`docker volume ls | grep tabletap` should list `tabletap_media` besides
`tabletap_pgdata`.

**Restore drill** (do this on a throwaway host or a copy of the data, never as a
first attempt during an incident):

```bash
cd /srv/tabletap
DUMP=/var/backups/tabletap/db-2026-11-28-0317.dump
MEDIA=/var/backups/tabletap/media-2026-11-28-0317.tar.gz

docker compose -f docker-compose.prod.yml stop backend
docker compose -f docker-compose.prod.yml exec -T db \
  pg_restore -U tabletap -d tabletap --clean --if-exists < "$DUMP"
docker run --rm -v tabletap_media:/media -v "$(dirname "$MEDIA")":/backup alpine \
  sh -c "rm -rf /media/* && tar xzf /backup/$(basename "$MEDIA") -C /media"
docker compose -f docker-compose.prod.yml start backend
curl -fsS http://127.0.0.1:8000/health
```

Targets for this shape of deployment: **RPO 24 h, RTO under an hour**. A managed
PostgreSQL with point-in-time recovery is the upgrade when a day of orders is
worth more than the monthly database fee.

### 14.9 Updates and rollback

```bash
cd /srv/tabletap
git fetch --tags && git checkout v1.2.0            # a tag, never a moving branch

docker compose -f docker-compose.prod.yml up -d --build backend   # migrations run first
docker compose -f docker-compose.prod.yml logs --tail=30 backend
curl -fsS http://127.0.0.1:8000/health

docker run --rm -v "$PWD/frontend":/app -w /app node:22-bookworm-slim \
  sh -c "npm ci && VITE_API_BASE_URL=https://order.example.com npm run build"
sudo rsync -a --delete frontend/dist/ /var/www/tabletap/
```

The database is only ever ahead-compatible, so the rollback path is
`git checkout <previous-tag>` and rebuild **both** parts. Never run
`alembic downgrade` on production during service hours; write the compensating
migration instead. Stale service workers are the usual "the deploy did nothing"
report — `sw.js` is served `no-cache` and `autoUpdate` takes the new build on the
next navigation, so have the user close the tab and reopen rather than debugging
the backend.

**Never:** run `seed.py` in production, publish port 8000 to the internet, put a
gateway secret or the JWT key in the frontend bundle, or run two API containers
while the SSE broker is in-process.

### 14.10 Day-to-day operations

- **Logs:** `docker compose -f docker-compose.prod.yml logs -f backend`. Order id,
  tenant slug, status transition and payment outcome are logged; card numbers and
  wallet credentials never are. Cap Docker's log files in `/etc/docker/daemon.json`
  (`"log-opts": {"max-size": "10m", "max-file": "3"}`) or a year of JSON logs
  will find the disk for you.
- **Monitoring:** poll `/health` from outside every 30–60 s (a free uptime service
  is enough). Alert on 5xx rate, p95 latency above 800 ms, payment verification
  failures, SSE reconnect rate, disk above 80 %, and a backup that did not run.
- **`down` keeps data, `down -v` destroys it.** `docker compose -f
  docker-compose.prod.yml down` stops the stack and leaves both volumes intact;
  adding `-v` deletes PostgreSQL and every dish photo. Use `down` for restarts.
- **Restarts and reboots:** both services are `restart: unless-stopped`, so the
  stack comes back after a reboot without a login. The host needs nothing else
  running except Nginx and Docker.
- **Disk housekeeping:** `docker system prune -f` clears old build layers; it
  does not touch named volumes. Do not prune volumes.
- **Staging:** if you want one, use the same shape on a second hostname with
  `ESEWA_ENV=sandbox`/`KHALTI_ENV=sandbox` and a separate `SECRET_KEY` and
  database. Never point staging at production gateways; the sandbox credentials
  are shared by every Nepali developer (see §10).

### 14.11 When one box is no longer enough

The single-VPS design has three explicit ceilings, each with a known upgrade:

1. **Two API instances** need the Redis fan-out for SSE (roadmap #2), because the
   broker is per process. Until then, scale the host, not the replicas.
2. **Dish photos on local disk** need object storage plus a CDN before more than
   one API instance, since `/media/...` would otherwise resolve to whichever
   container answered.
3. **Backups on the same disk** need off-host copies or managed PostgreSQL with
   PITR; otherwise a lost VPS is a lost business.

Beyond that: CI (lint, typecheck, `alembic upgrade head` against a throwaway
database, `npm run build`) on every tag, deploy API instances one at a time,
keep migrations additive (add column → backfill → switch reads → drop later), and
add row-level security once more than one operator can reach the database.

---

## Implementation status

What actually runs in this repository today:

| Area | Status |
| --- | --- |
| Monorepo, Docker Compose (PostgreSQL 16 + API + Vite), env template | ✅ working |
| Async SQLAlchemy schema (13 tables) with strict `restaurant_id`, CHECK constraints and unique QR tokens | ✅ working |
| Alembic wired to settings, initial migration applied from scratch | ✅ working |
| Public tenant-scoped API: restaurant, menu (with modifier groups), table context | ✅ working |
| `/health` with database probe; CORS; structured settings | ✅ working |
| Idempotent Himalayan Spice seed (6 tables, 2 users, 12 dishes, 4 modifier groups) | ✅ working |
| PWA shell, Tailwind, Zustand store, offline menu caching (NetworkFirst) | ✅ working |
| Decimal NPR helpers (rounding, gateway paisa/rupee conversion, lakh formatting) | ✅ working |
| Staff auth (JWT with tenant + role claims), `require_staff` / `require_admin` | ✅ working |
| Order placement with server-side pricing, frozen snapshots, per-tenant numbering | ✅ working |
| Order status transitions (`PENDING`→`ACCEPTED`→…→`SERVED`, cancel) with 409 on illegal moves | ✅ working |
| SSE stream of new orders and status changes (in-process broker, heartbeat, `?token=`) | ✅ working |
| Tables: list, create, toggle active, QR preview + SVG/high-res PNG downloads and print card | ✅ working |
| Bills: itemised from snapshots, service charge, 13% VAT, idempotent regeneration | ✅ working |
| eSewa ePay v2: signed form, callback HMAC check, status-endpoint verification | ✅ working (sandbox returned `NOT_FOUND` for an unpaid reference; forged callbacks are rejected) |
| Khalti ePayment: initiate + lookup | ✅ implemented; needs `KHALTI_SECRET_KEY` to exercise |
| Cash settlement by staff (fails other pending attempts, row-locked) | ✅ working |
| Idempotent settlement: replay returns the paid bill / 409, concurrent cash taps record one payment | ✅ working |
| Tenant isolation on every staff/admin query (slug mismatch 403, foreign row id 404) | ✅ verified with a two-tenant harness |
| Customer view: dietary filters + search, customisation drawer, cart/checkout, live session + bill drawer, EN/नेपाली, Data Saver | ✅ working |
| Offline: IndexedDB menu cache, queued order outbox with retry banner, PWA app-shell precache | ✅ working |
| Staff view: live KDS (SSE + 10 s polling, chime, allergy/lactose/low-sugar badges, large status actions), stock board, table manager, cashier panel | ✅ working |
| Admin console: menu + modifier builder with server-side WebP compression, team accounts, tax/gateway settings, daily analytics + CSV export | ✅ working |
| Server-side order idempotency key, Redis fan-out for multiple API workers | 🚧 not built |
| Refund state, split bills, `audit_logs`, RLS, rate limiting | 🚧 not built |

The customer UI renders the live menu (via `/api/public/r/{slug}/context`, with
`?k=` from the QR), takes orders offline-first, and tracks the table's orders and
bill against `GET /api/public/sessions/{id}`.

---

## Roadmap

1. Server-side idempotency key so a retried offline order can never duplicate.
2. Signed short-lived SSE tickets instead of `?token=`, and Redis fan-out beyond one API worker.
3. Split bills, refund state, and a printable VAT invoice with PAN/VAT number.
4. Multi-table QR print sheet (PDF) and per-tenant custom domains.
5. Reconciliation report and audit-log viewer.
6. KMS envelope encryption for tenant gateway secrets.
7. PWA polish: install prompt and responsive image variants.
8. WhatsApp/SMS order confirmation for takeaway.
9. IRD CBMS invoice adapter (only for tenants that need it).
10. Multi-outlet chains: one owner, several `restaurants`, shared menu templates.

---

## License

Proprietary and confidential. This is a commercial product; no license is granted
for redistribution or resale. © TableTap.
