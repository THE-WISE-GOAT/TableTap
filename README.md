# TableTap

QR ordering, kitchen display and billing for Nepali restaurants. Multi-tenant,
NPR-native, and built to keep working on a weak connection.

**Status:** the customer, staff and restaurant-admin apps work. The platform
Superadmin backend is complete; its console is only partly built. A public
deployment is not live yet (see below).

---

## Quick Start, Live Links & Demo Credentials

### Live links

| What | URL | State on 9 Dec 2026 |
| --- | --- | --- |
| Web app (local) | <http://127.0.0.1:15174> | Running, HTTP 200 |
| API health | <http://127.0.0.1:18001/health> | `{"status":"ok","database":"ok"}` |
| API docs | <http://127.0.0.1:18001/docs> | Development only |
| `tabletap.anupguragain.com.np` | — | **Not deployed.** The hostname has no DNS record. |

The three containers (`tabletap-db`, `tabletap-backend`, `tabletap-frontend`)
were up when this file was written. Platform and tenant hostnames are described
in [Option A](#option-a-anupguragaincomnp-routing).

### Start from scratch

```bash
cp .env.example .env
docker compose up -d --build          # PostgreSQL 16, FastAPI, Vite
docker compose exec backend python seed.py
```

`seed.py` is idempotent. It prints every login and every table QR URL.

### Create a restaurant (zero config)

Open <http://127.0.0.1:15174/superadmin/login>, sign in, then **Restaurants &
hotels → Add Restaurant / Hotel** and pick a starter pack:

| Pack | Code | Gets |
| --- | --- | --- |
| Fast Food | `fast-food` | Burgers, fries, wraps, momo combos, shakes; 0% service charge |
| Cafe & Bakery | `cafe-bakery` | Espresso, iced coffee, teas, pastries, sandwiches; milk and syrup add-ons |
| Thakali Kitchen | `thakali-kitchen` | Thakali sets, gundruk/aloo tama, sekuwa/sukuti, chiura/dhido |

Each pack creates the tenant, its owner login, a paid term, **10 dine-in tables
(`01`–`10`) plus a `TA` takeaway counter**, and **100 menu items** across food,
sides, drinks and desserts with add-on groups, dietary/allergen tags, a photo,
colours, receipt text and billing defaults (NPR, VAT, service charge) in one
transaction. The new restaurant answers on
`<slug>.anupguragain.com.np` with no DNS, certificate or Nginx change.

Spice level is assigned **per dish**, never per category. A pack marks only the
dishes that support it (spicy burgers, wings, momos, Thakali curries) with the
`Spice Level` group, so plain burgers, drinks and desserts show no heat choice.
Admins tick groups on each dish in **Menu → Edit dish → Modifier groups**. If a
tenant was seeded by an older pack, reconcile its existing links with the
idempotent repair helper (dry run first, then apply):

```bash
docker compose exec backend python repair_menu_modifiers.py
docker compose exec backend python repair_menu_modifiers.py --apply
```

| Port (host → container) | Service |
| --- | --- |
| `15174 → 5173` | Vite dev server |
| `18001 → 8000` | FastAPI |
| `55432 → 5432` | PostgreSQL |

### Demo credentials

**Platform Superadmin** (separate identity, separate token, not a tenant user):

| Email | Password |
| --- | --- |
| `superadmin@tabletap.test` | `SuperAdmin@123` |

**Three dummy restaurants, one per starter template, each with 100 menu items,
10 dine-in tables and a takeaway counter.** Staff accounts are for the POS/KDS
screens.

| Restaurant (slug) | Template | Restaurant Admin | Staff / POS |
| --- | --- | --- | --- |
| Himalayan Thakali Ghar (`himalayan-spice`) | Thakali Kitchen | `admin@himalayanspice.test` / `Admin@123` | `staff@himalayanspice.test` / `Staff@123` |
| Lumbini Bakehouse & Cafe (`lumbini-khaja-ghar`) | Cafe & Bakery | `admin@lumbinikhajaghar.test` / `Lumbini@123` | `staff@lumbinikhajaghar.test` / `LumbiniStaff@123` |
| SuperRestro Burger Co. (`superrestro`) | Fast Food | `admin@superrestro.test` / `SuperRestro@123` | `staff@superrestro.test` / `SandboxStaff@123` |

`seed.py` is idempotent. It reuses the slugs, logins, QR tokens, subscription
and ledger, refreshes branding, and reconciles each menu to its 100-item
catalog (adds, updates, removes) on every run. Old orders keep their frozen
line snapshots. These passwords are development data: never seed production.
All four logins returned HTTP 200 on the running stack.

**Demo sign-in buttons.** In a development build (`npm run dev`), or a build
with `VITE_DEMO_MODE=true`, the owner/staff sign-in page shows one-tap **Demo
owner** / **Demo staff** buttons for the seeded restaurants, and the Superadmin
login shows a **Demo superadmin** button. Production builds without the flag
show no demo credentials.

### QR and takeaway example URLs

A dine-in link needs the table's `qr_token` in `?k=`. Without it the page shows
a "scan the QR on your table" prompt. Takeaway needs no token.

| Link | URL |
| --- | --- |
| Himalayan Thakali Ghar, table 05 | <http://127.0.0.1:15174/r/himalayan-spice/t/05?k=404xCBMmy5t4rHdbHg590fn3M4esli_l> |
| Himalayan Thakali Ghar, table 01 | <http://127.0.0.1:15174/r/himalayan-spice/t/01?k=XKrDyU3BhmbuZgp4ZtTwH2ZoSisMRzXp> |
| Himalayan Thakali Ghar, takeaway | <http://127.0.0.1:15174/r/himalayan-spice/takeaway> |
| Lumbini Bakehouse, table 01 | <http://127.0.0.1:15174/r/lumbini-khaja-ghar/t/01?k=U14M98PetVGOB4uDF2cX2M8NOvi3jE9z> |
| Lumbini Bakehouse, takeaway | <http://127.0.0.1:15174/r/lumbini-khaja-ghar/takeaway> |
| Restaurant admin, Himalayan Thakali Ghar | <http://127.0.0.1:15174/admin/himalayan-spice> |
| Staff POS / KDS, Himalayan Thakali Ghar | <http://127.0.0.1:15174/staff/himalayan-spice> |

Tokens above belong to the current seeded database. A fresh database gets new
tokens — run `docker compose exec backend python seed.py` and read its output, or
open **Admin → Tables & QR**.

Every tenant has tables `01`–`10` plus the `TA` takeaway counter. Table
numbers are strings, so the URL is `/t/05`, not `/t/5`.

### Menu photos

49 food and drink photos live in `frontend/public/assets/menu/*.webp` (480 px,
about 20 KB each, ~1 MB in total). Every catalog item stores
`/assets/menu/<name>.webp` in `image_url`; `mediaUrl()` serves `/assets/` paths
from the frontend origin and only prefixes the API for `/uploads/` and
`/media/`. Replace a photo by writing the file with the same name, or upload a
new one in **Admin → Menu**.

### Production deployment

`deploy/AZURE_DEPLOY.md` has the exact Azure CLI and Cloudflare steps for
`anupguragain.com.np`: ACR image build, Container App on port 3000, PostgreSQL
over TLS, the wildcard Worker, and smoke tests for `/`, `/t/5`, `/takeaway`,
`/admin` and `/staff`. The production image (`backend/Dockerfile.prod`) builds
the SPA and runs `alembic upgrade head` in its entrypoint; `seed.py` is never run
in production.

### Per-restaurant theme

Each tenant stores `primary_color` and `accent_color` (set by its starter pack,
editable in **Admin → Settings**). Tailwind's `brand-*` palette reads CSS channel
variables, and `src/lib/branding.ts` rewrites them from the saved hex values.
The diner menu, staff POS/KDS and owner console therefore share the restaurant’s
colours in light and dark mode; the package screens stay neutral. Settings also
shows a pictorial **receipt preview** (header, sample lines, service charge, VAT,
total and footer) and live-re-skins the console while colours are edited.

### eSewa and Khalti sandbox

eSewa UAT values are published and shared. They work with no setup:

| Field | Value |
| --- | --- |
| eSewa ID | `9806800001` … `9806800005` |
| Password | `Nepal@123` |
| MPIN (app) | `1122` |
| Token / OTP | `123456` |
| Product code | `EPAYTEST` |
| Secret key | `8gBm/:&EnhH.1/q` |
| Checkout form | `https://rc-epay.esewa.com.np/api/epay/main/v2/form` |
| Status check | `https://rc.esewa.com.np/api/epay/transaction/status/` |

Khalti does **not** publish sandbox keys. Create a sandbox merchant at
`test-admin.khalti.com` (login OTP `987654`), copy its "live secret key" into
`KHALTI_SECRET_KEY`, and restart the API. Test wallets are
`9800000000`–`9800000005`, MPIN `1111`, transaction OTP `987654`.

Until `KHALTI_SECRET_KEY` is set, Khalti checkout fails and cash/eSewa still
work. Both gateways are sandbox-only here: `ESEWA_ENV` and `KHALTI_ENV` are
`sandbox` in `.env.example`.

---

## Option A: anupguragain.com.np routing

The app resolves tenants from the hostname. `X-TableTap-Host` wins over `Host`,
so a proxy can pass the public name in a header. The browser does the same
check client-side (`frontend/src/lib/tenantHost.ts`).

| URL | Example | Current state |
| --- | --- | --- |
| `tabletap.anupguragain.com.np/` | Platform home | works (short page, no marketing site) |
| `tabletap.anupguragain.com.np/superadmin` | Superadmin console | works |
| `tabletap.anupguragain.com.np/superadmin/login` | Platform sign-in | works |
| `<slug>.anupguragain.com.np/t/<tableNo>` | `himalayan-spice.anupguragain.com.np/t/05?k=<qr_token>` | works |
| `<slug>.anupguragain.com.np/takeaway` | Takeaway ordering | works |
| `<slug>.anupguragain.com.np/admin` | Restaurant admin | works |
| `<slug>.anupguragain.com.np/staff` | Staff POS and kitchen display | works |
| `<slug>.anupguragain.com.np/payment/success/<billId>` | Gateway return | works |

How it is wired:

- `backend/app/core/hosts.py` parses the host, protects reserved labels
  (`tabletap`, `www`, `admin`, `api`, `app`, `staff`, …) and returns a
  `tenant`/`platform`/`unknown` result. A multi-label host is `unknown`.
- Middleware stores that result on `request.state` for every request, and
  `GET /api/public/host-context` returns it with the restaurant record (or
  `null` when the tenant is missing or inactive).
- `frontend/src/lib/tenantHost.ts` reads `VITE_PLATFORM_DOMAIN`, so a tenant host
  serves `/t/:table`, `/takeaway`, `/admin` and `/staff` without a slug in the
  path. The platform host keeps the path routes (`/r/<slug>/…`, `/admin/<slug>`,
  `/staff/<slug>`) for local development and the demo button.
- Wildcard DNS (`*.anupguragain.com.np`) and one wildcard TLS certificate cover
  every tenant. A new restaurant needs **no** DNS record, certificate or Nginx
  entry. Both are one-time server setup, not per-tenant work.
- Nginx must proxy every hostname to the same app. No rewrite is needed: the
  router selects by host before it reads the path.

Rules:

- The tenant is public identity, never authorisation. The API still resolves
  `restaurant_id` from the database on every query.
- A table number is not a secret. The `?k=<qr_token>` value authorises ordering.
- Superadmin stays on the platform host. Owners and staff never need it.
- Local dev can use `himalayan-spice.localhost:15174` (Chromium resolves it to
  loopback). Add that origin to `BACKEND_CORS_ORIGINS` if you test it locally;
  in production the API and app share an origin.

---

## Stack

| Layer | Choice |
| --- | --- |
| Frontend | React 19, TypeScript 5.7, Vite 6, React Router 7, Zustand 5, Tailwind 3.4, `vite-plugin-pwa` |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2 async + asyncpg, Alembic, PyJWT, pwdlib (Argon2), Pillow, `qrcode[pil]` |
| Database | PostgreSQL 16, JSONB, native enums, row locks |
| Money | `Numeric(10,2)` NPR in the database, `Decimal` in Python, decimal strings in JSON. No floats. |

## Repository layout

```
backend/
├── app/api/            auth, public_menu, orders, billing, tables, staff_ops,
│                       admin_menu, admin, admin_subscription, superadmin
├── app/core/           config, hosts, money, pricing, security, realtime (SSE),
│                       payments (eSewa/Khalti), qr, subscriptions,
│                       starter_templates.py (the 3 packs)
├── app/services/       images.py (WebP variants), provisioning.py (apply a pack)
├── alembic/versions/   6 migrations
├── tests/              6 pytest files (need PostgreSQL)
├── seed.py             3 demo tenants + Superadmin (idempotent)
├── repair_menu_modifiers.py  per-item spice repair for old seeded menus
└── create_tenant.py    production bootstrap: one tenant + one owner
frontend/src/
├── App.tsx             customer, /staff/:slug, /admin/:slug, /payment/*
├── lib/                api.ts (ApiError.code), tenantHost.ts, money.ts,
│                       datetime.ts, i18n.ts
├── store/              menu, cart, session, outbox, preferences, theme
├── pages/customer/     menu, dish drawer, cart, session and bill drawer
├── pages/staff/        login, KDS, bills, tables/QR, stock, api client
├── pages/admin/        menu builder, modifiers, team, settings, analytics,
│                       subscription and billing
└── pages/superadmin/   SuperadminApp shell, login, overview, restaurants,
                        payments queue, API client and session store
```

## Main API routes

All money is returned as strings. Tenant writes are refused once the paid term
ends; reads stay open.

| Route | Purpose |
| --- | --- |
| `POST /api/auth/login`, `GET /api/auth/me` | Staff/owner login (email is globally unique) |
| `GET /api/public/host-context` | Resolve the tenant from `X-TableTap-Host` (or `Host`) |
| `GET /api/public/r/{slug}/context` | Menu + table context, gzip + ETag, 304 support |
| `POST /api/public/r/{slug}/orders` | Place an order; server prices it; idempotency key |
| `GET /api/public/sessions/{id}` | Live orders and bill for one table/takeaway session |
| `POST /api/public/sessions/{id}/bill` | Create/recalculate the itemised bill |
| `POST /api/public/bills/{id}/esewa/initiate\|verify` | eSewa ePay v2, verified server-side |
| `POST /api/public/bills/{id}/khalti/initiate\|lookup` | Khalti ePayment, lookup before settling |
| `GET /api/staff/r/{slug}/orders` | KDS snapshot (SSE stream is `/stream?token=`) |
| `GET /api/staff/r/{slug}/bills` | Open bills for the cashier |
| `GET /api/staff/r/{slug}/menu/stock` | 86 board (stock snapshot) |
| `PATCH /api/staff/r/{slug}/menu/items/{id}/availability` | Mark a dish available or sold out |
| `GET/POST/PATCH /api/staff/r/{slug}/tables` | Tables, `qr.svg` and `qr.png` downloads |
| `PATCH /api/staff/orders/{id}/status` | Accept → preparing → ready → served, or cancel |
| `POST /api/staff/bills/{id}/cash` | Cash settlement, row-locked against double taps |
| `GET /api/admin/r/{slug}/menu` | Full menu, including unavailable items and groups |
| `POST /api/admin/menu/items/{id}/image` | Upload a dish photo; 320/640/960 WebP variants |
| `GET/POST/PATCH /api/admin/r/{slug}/staff` | Team accounts |
| `GET/PATCH /api/admin/r/{slug}/settings` | VAT, service charge, gateway keys |
| `GET /api/admin/r/{slug}/analytics` (+ `.csv`) | Daily sales report |
| `GET /api/admin/subscription/status`, `POST …/renew` | Plan, state, ledger; renewal request |
| `POST /api/superadmin/auth/login` | Superadmin login (`scope=superadmin`) |
| `GET /api/superadmin/starter-templates` | The three packs and their defaults |
| `GET/POST /api/superadmin/restaurants` | Tenant list; create tenant + owner + first term (`template_code` provisions the pack) |
| `PATCH /api/superadmin/restaurants/{id}/status` | `manual_cutoff`, `is_active`, admin password reset |
| `POST /api/superadmin/restaurants/{id}/subscriptions` | Extend or change plan without payment |
| `GET /api/superadmin/payments?status=` | Renewal queue |
| `PATCH /api/superadmin/payments/{id}` | Approve (extends term) or reject, with notes |
| `POST /api/superadmin/demo-admin-token` | Admin token for `superrestro` only |

## Data model

17 tables. Timestamps are UTC `timestamptz`; money is `Numeric(10,2)` NPR.

| Group | Tables |
| --- | --- |
| Tenancy and access | `restaurants`, `users`, `restaurant_tables`, `platform_admins` |
| Menu | `menu_categories`, `menu_items`, `modifier_groups`, `modifier_options`, `menu_item_modifier_groups` |
| Service | `table_sessions`, `orders`, `order_items` |
| Diner money | `bills`, `payments` |
| TableTap's own revenue | `subscription_plans`, `saas_subscriptions`, `saas_payments` |

`saas_payments` is the platform's renewal ledger. It never mixes with
`payments`, which records a diner paying for food.

`restaurants` also stores `primary_color`, `accent_color`, `logo_url`,
`receipt_header`, `receipt_footer` and `starter_template`.
`restaurant_tables.is_takeaway` marks the counter whose QR opens the takeaway
menu instead of a dine-in session.

Plans: `1M` रू1,500 · `3M` रू4,000 · `6M` रू7,500 · `1Y` रू14,000.
A term has `starts_at`, `ends_at` and `grace_ends_at` (default 3 days).
Superadmin `manual_cutoff` forces the tenant to `EXPIRED`.

## What is implemented, and what is being added

### Implemented in the codebase

| Area | State |
| --- | --- |
| Docker Compose dev stack, env template, `/health` with DB probe | working |
| 3-tenant seed with Nepali/English menus, modifiers, tables, plans, ledger entries | working |
| Staff auth: JWT with `sub`, `restaurant_id`, `role`, `scope=staff`; DB re-check per request | working |
| Customer menu: diet filters, search, EN/नेपाली, Data Saver, dish drawer, cart | implemented |
| Ordering: server-side pricing, frozen line snapshots, idempotency key, per-tenant numbering | working |
| Offline: precached PWA shell, `NetworkFirst` menu cache, IndexedDB outbox | implemented |
| Tables: create, deactivate, QR preview, SVG/PNG card download | working |
| Bills: service charge, VAT, idempotent regeneration | implemented |
| eSewa ePay v2: signed form, HMAC callback check, status verification | implemented; an unpaid sandbox reference returns `NOT_FOUND` |
| Khalti: initiate + lookup before settlement | code complete; needs `KHALTI_SECRET_KEY` |
| Cash settlement with row locks (one payment per bill) | working |
| Staff workspace: KDS (SSE + 10 s polling fallback), bills, tables, stock | implemented |
| Owner console (same shell, extra tabs): menu, modifiers, team, settings, analytics, subscription | implemented |
| Dish photo upload: JPEG/PNG/WebP → 320/640/960 WebP + blur placeholder | API working; the customer card shows the large image only |
| Subscription gating: grace = read + settle only; expired = ordering and edits refused (`SUBSCRIPTION_*` codes) | implemented |
| Admin **Subscription & Billing**: status, dates in Asia/Kathmandu, plan cards, renewal modal, ledger table | implemented |
| Light / Dark / System theme with a compact toggle in every nav | implemented |
| `PasswordInput` with accessible show/hide | used in all password forms |
| Superadmin API: tenants, cutoff/restore, activate/deactivate, plan change, password reset, payment queue, demo token | working |
| Superadmin console: overview, tenant table + create form, payments review with proof, demo handoff | implemented |
| Host-based tenant resolution (`X-TableTap-Host`, `Host`, `/api/public/host-context`) | implemented and checked with curl |
| Starter packs: 3 templates → 10 tables + TA counter, menu, add-ons, branding, billing defaults | implemented and checked end to end |
| Branding + receipt editing in Restaurant Admin → Settings | implemented and saved via API |
| Backend tests for payments, idempotency, session concurrency, superadmin scope, config | present, need a test database |

### Being added

| Area | State |
| --- | --- |
| Public landing page | `/` is a short placeholder, not a marketing page |
| Logo upload | Settings takes a logo URL; there is no file-upload picker yet |
| Seeded dish photos | `seed.py` creates no images, so demo dishes show the tinted placeholder tile |
| Responsive image rendering | API returns `image_urls` (320/640/960); the customer card uses one `image_url`, no `srcset` |
| Audit log, rate limiting, refunds, split bills, PAN/VAT invoice fields, RLS | not built |
| Redis fan-out for SSE; more than one API worker | not built (one worker only) |

The Superadmin API was checked against the running stack: the restaurant list and
the payments queue return 200 with the platform token, and a staff token gets
403. The console was opened in the browser: sign-in, Overview, Restaurants (with
the template picker), Payments history and the "View as Admin (SuperRestro
Demo)" hand-off all render and load data.

## Seed, test and migrate

```bash
# Seed (idempotent) and reset one tenant
docker compose exec backend python seed.py

# Frontend checks
cd frontend && npm run typecheck && npm run build

# Backend tests: drops and recreates tabletap_test
docker compose exec -T \
  -e TEST_DATABASE_URL=postgresql+asyncpg://tabletap:tabletap_dev_password@db:5432/tabletap_test \
  -w /app backend python -m pytest -q

# Migrations
docker compose exec backend alembic upgrade head
docker compose exec backend alembic revision --autogenerate -m "add x"
```

The tests need PostgreSQL (JSONB, UUID, row locks). No test calls eSewa or
Khalti; each adapter is mocked.

## Configuration notes

- **Frontend origin** — `VITE_API_BASE_URL` is baked in at build time. Set it to
  the public origin before `npm run build`.
- **CORS** — `BACKEND_CORS_ORIGINS` is an exact list. No wildcards.
- **Secrets** — `SECRET_KEY` must be 32+ characters and is rejected in
  production if it is the committed dev value. Gateway secrets are backend-only;
  never use a `VITE_` name for them.
- **Ports** — the dev stack avoids common ports: 15174 (web), 18001 (API),
  55432 (Postgres). All are bound to `127.0.0.1`.
- **Uploads** — `/media` (compressed proofs, legacy photos) and `/uploads`
  (320/640/960 dish variants). Back both up with the database.
- **Production stack** — `docker-compose.prod.yml` runs PostgreSQL and the API
  only, on 127.0.0.1. Nginx serves the built frontend and proxies `/api`,
  `/media` and `/uploads`.

## License

Proprietary and confidential. No right to redistribute or resell is granted.
© TableTap.
