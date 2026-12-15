# TableTap

QR ordering, kitchen display and billing for Nepali restaurants. Multi-tenant,
NPR-native, and built to keep working on a weak connection.

**Status:** deployed and live on Azure Container Apps with wildcard subdomain
routing (`*.anupguragain.com.np`). Customer, staff, restaurant-admin and
platform Superadmin portals are all operational.

---

## Quick Start, Live Links & Accounts

### Live deployment (14 Dec 2026)

| What | URL | State |
| --- | --- | --- |
| Platform home | [https://tabletap.anupguragain.com.np](https://tabletap.anupguragain.com.np) | Live, HTTP 200 |
| Platform Superadmin | [https://tabletap.anupguragain.com.np/superadmin/login](https://tabletap.anupguragain.com.np/superadmin/login) | Live, HTTP 200 |
| API health | [https://tabletap.anupguragain.com.np/health](https://tabletap.anupguragain.com.np/health) | `{"status":"ok","service":"TableTap","env":"production","database":"ok"}` |
| Tenant takeaway (`ram-khajaghar`) | [https://ram-khajaghar.anupguragain.com.np/takeaway](https://ram-khajaghar.anupguragain.com.np/takeaway) | Live, HTTP 200 |
| Tenant table 01 QR (`ram-khajaghar`) | [https://tabletap.anupguragain.com.np/r/ram-khajaghar/t/01?k=oOD_aq2sf6mjJVCpTLwa801XKzLczcgI](https://tabletap.anupguragain.com.np/r/ram-khajaghar/t/01?k=oOD_aq2sf6mjJVCpTLwa801XKzLczcgI) | Live |
| Tenant admin (`ram-khajaghar`) | [https://ram-khajaghar.anupguragain.com.np/admin](https://ram-khajaghar.anupguragain.com.np/admin) | Live, HTTP 200 |
| Tenant staff (`ram-khajaghar`) | [https://ram-khajaghar.anupguragain.com.np/staff](https://ram-khajaghar.anupguragain.com.np/staff) | Live, HTTP 200 |

### Platform Superadmin capabilities

- Dedicated Superadmin console on the platform host (`/superadmin/login`), with a separate identity and token (never a tenant user).
- Overview of all restaurants, subscriptions and the renewal payment queue.
- Create a restaurant or hotel in one step: tenant, owner login, paid term and starter pack (10 tables, takeaway counter, 100 menu items).
- Manage tenants: activate/deactivate, force `manual_cutoff` to `EXPIRED`, extend or change plan without payment.
- Reset a restaurant admin password.
- Review renewal payments: approve (extends term) or reject, with notes and proof images.
- Demo handoff: issue an admin token for `superrestro` only.
- Profile and security: avatar upload and password change.
- Platform features: wildcard subdomain routing (`*.anupguragain.com.np`), three starter packs (Fast Food, Cafe & Bakery, Thakali Kitchen), per-restaurant branding and billing defaults, NPR `Numeric(10,2)` / `Decimal` money, eSewa and Khalti gateways, SSE live updates, PWA offline shell and host-based tenant resolution.

### Live staff account

| Role / Tenant | Name | Sign-in URL | Email | Password |
| --- | --- | --- | --- | --- |
| Staff (`ram-khajaghar`) | Ramesh Dhungana | [https://ram-khajaghar.anupguragain.com.np/staff](https://ram-khajaghar.anupguragain.com.np/staff) | `ramesh@testgmail.com` | `Ramesh@123` |

### Local development quick start

| What | URL | Notes |
| --- | --- | --- |
| Web app (local) | [http://127.0.0.1:15174](http://127.0.0.1:15174) | Vite dev server |
| API health (local) | [http://127.0.0.1:18001/health](http://127.0.0.1:18001/health) | `{"status":"ok","database":"ok"}` |
| API docs (local) | [http://127.0.0.1:18001/docs](http://127.0.0.1:18001/docs) | Development only |

```bash
cp .env.example .env
docker compose up -d --build          # PostgreSQL 16, FastAPI, Vite
docker compose exec backend python seed.py
```

`seed.py` is idempotent. It prints every login and every table QR URL.

| Port (host → container) | Service |
| --- | --- |
| `15174 → 5173` | Vite dev server |
| `18001 → 8000` | FastAPI |
| `55432 → 5432` | PostgreSQL |

### Create a restaurant (zero config)

Open [https://tabletap.anupguragain.com.np/superadmin/login](https://tabletap.anupguragain.com.np/superadmin/login) (or
[http://127.0.0.1:15174/superadmin/login](http://127.0.0.1:15174/superadmin/login) locally), sign in, then
**Restaurants & hotels → Add Restaurant / Hotel** and pick a starter pack:

| Pack | Code | Gets |
| --- | --- | --- |
| Fast Food | `fast-food` | Burgers, fries, wraps, momo combos, shakes; 0% service charge |
| Cafe & Bakery | `cafe-bakery` | Espresso, iced coffee, teas, pastries, sandwiches; milk and syrup add-ons |
| Thakali Kitchen | `thakali-kitchen` | Thakali sets, gundruk/aloo tama, sekuwa/sukuti, chiura/dhido |

Each pack creates the tenant, its owner login, a paid term, **10 dine-in tables
(`01`–`10`) plus a `TA` takeaway counter**, and **100 menu items** across food,
sides, drinks and desserts with add-on groups, dietary/allergen tags, bundled
WebP dish photos, colours, receipt text and billing defaults (NPR, VAT, service
charge) in one transaction. The new restaurant answers on
`<slug>.anupguragain.com.np` with no DNS, certificate or proxy change.

Spice level is assigned **per dish**, never per category. A pack marks only the
dishes that support it (burgers, peri peri fries, momos, Thakali curries) with
the `Spice Level` group, so drinks, desserts and plain fried items show no heat
choice. Admins tick groups on each dish in **Menu → Edit dish → Modifier
groups**. If a tenant was seeded by an older pack, reconcile its existing links
with the idempotent repair helper (dry run first, then apply):

```bash
# Local Docker Compose
docker compose exec backend python repair_menu_modifiers.py
docker compose exec backend python repair_menu_modifiers.py --apply

# Azure Container Apps
az containerapp exec --name tabletap-app --resource-group slink-rg \
  --command "python /app/repair_menu_modifiers.py --apply"
```

### Local demo credentials (when `seed.py` is run in dev)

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
line snapshots. These passwords are development data: never set `SEED_DEMO=true`
or run `seed.py` on production.

**Demo sign-in buttons.** In a development build (`npm run dev`), or a build
with `VITE_DEMO_MODE=true`, the owner/staff sign-in page shows one-tap **Demo
owner** / **Demo staff** buttons for the seeded restaurants, and the Superadmin
login shows a **Demo superadmin** button. Production builds omit `VITE_DEMO_MODE`
and show no demo credentials.

### QR and takeaway example URLs

A dine-in link needs the table's `qr_token` in `?k=`. Without it the page shows
a "scan the QR on your table" prompt. Takeaway needs no token.

| Link | URL |
| --- | --- |
| Ram Khajaghar, takeaway (live) | [https://ram-khajaghar.anupguragain.com.np/takeaway](https://ram-khajaghar.anupguragain.com.np/takeaway) |
| Ram Khajaghar, table 01 QR (live) | [https://tabletap.anupguragain.com.np/r/ram-khajaghar/t/01?k=oOD_aq2sf6mjJVCpTLwa801XKzLczcgI](https://tabletap.anupguragain.com.np/r/ram-khajaghar/t/01?k=oOD_aq2sf6mjJVCpTLwa801XKzLczcgI) |
| Himalayan Thakali Ghar, table 05 (local) | [http://127.0.0.1:15174/r/himalayan-spice/t/05?k=404xCBMmy5t4rHdbHg590fn3M4esli_l](http://127.0.0.1:15174/r/himalayan-spice/t/05?k=404xCBMmy5t4rHdbHg590fn3M4esli_l) |
| Himalayan Thakali Ghar, takeaway (local) | [http://127.0.0.1:15174/r/himalayan-spice/takeaway](http://127.0.0.1:15174/r/himalayan-spice/takeaway) |
| Restaurant admin, Himalayan Thakali Ghar (local) | [http://127.0.0.1:15174/admin/himalayan-spice](http://127.0.0.1:15174/admin/himalayan-spice) |
| Staff POS / KDS, Himalayan Thakali Ghar (local) | [http://127.0.0.1:15174/staff/himalayan-spice](http://127.0.0.1:15174/staff/himalayan-spice) |

Fresh QR tokens for any restaurant are available in **Admin → Tables & QR**.
Every tenant has tables `01`–`10` plus the `TA` takeaway counter. Table numbers
are strings, so the URL is `/t/05`, not `/t/5`.

### Menu photos

49 food and drink photos live in `frontend/public/assets/menu/*.webp` (480 px,
about 20 KB each, ~1 MB in total). Starter packs and `seed.py` attach
`/assets/menu/<name>.webp` in `image_url`; `mediaUrl()` serves `/assets/` paths
from the frontend origin and only prefixes the API for `/uploads/` and
`/media/`. Replace a photo by writing the file with the same name, or upload a
new one in **Admin → Menu**.

### Production deployment

`deploy/AZURE_DEPLOY.md` documents the Azure CLI and Cloudflare steps for
`anupguragain.com.np`:

- **Registry & Container App:** `slinkregistry2026.azurecr.io/tabletap` deployed
  to `tabletap-app` in resource group `slink-rg` (`koreacentral`), listening on
  port `3000` as non-root user `tabletap` (`UID 10001`).
- **Entrypoint:** `backend/Dockerfile.prod` builds the React SPA into
  `/app/frontend_dist` and runs `alembic upgrade head` automatically on boot
  before starting Uvicorn with **1 worker** (required so the in-process SSE
  broker delivers live events to all connected clients).
- **Storage:** `/app/uploads` (user avatars and 320/640/960 dish photo variants)
  and `/app/media` require a persistent volume/Azure Files share writable by
  `UID 10001` to survive container restarts.

### Per-restaurant theme

Each tenant stores `primary_color` and `accent_color` (set by its starter pack,
editable in **Admin → Settings**). Tailwind's `brand-*` palette reads CSS channel
variables, and `src/lib/branding.ts` rewrites them from the saved hex values.
The diner menu, staff POS/KDS and owner console therefore share the restaurant’s
colours in light and dark mode; the package screens stay neutral. Settings also
shows a pictorial **receipt preview** (header, sample lines, service charge, VAT,
total and footer) and live-re-skins the console while colours are edited.

### eSewa and Khalti gateways

Sandbox defaults work with no setup in development:

| Field | Value |
| --- | --- |
| eSewa ID | `9806800001` … `9806800005` |
| Password | `Nepal@123` |
| MPIN (app) | `1122` |
| Token / OTP | `123456` |
| Product code | `EPAYTEST` |
| Secret key | `8gBm/:&EnhH.1/q` |
| Checkout form | [https://rc-epay.esewa.com.np/api/epay/main/v2/form](https://rc-epay.esewa.com.np/api/epay/main/v2/form) |
| Status check | [https://rc.esewa.com.np/api/epay/transaction/status/](https://rc.esewa.com.np/api/epay/transaction/status/) |

Khalti sandbox merchant keys can be created at `test-admin.khalti.com` (login
OTP `987654`, test wallets `9800000000`–`9800000005`, MPIN `1111`, OTP
`987654`). For production payments, configure `ESEWA_ENV=production`,
`KHALTI_ENV=production`, production gateway URLs, `PAYMENT_SUCCESS_URL`,
`PAYMENT_FAILURE_URL`, and per-tenant merchant credentials in **Admin →
Settings**.

---

## Option A: anupguragain.com.np routing

The app resolves tenants from the hostname. `X-TableTap-Host` wins over `Host`,
so a proxy or Cloudflare Worker can pass the public name in a header. The
browser does the same check client-side (`frontend/src/lib/tenantHost.ts`).

| URL | Example | Current state |
| --- | --- | --- |
| `tabletap.anupguragain.com.np/` | Platform home | Live |
| `tabletap.anupguragain.com.np/superadmin` | Superadmin console | Live |
| `tabletap.anupguragain.com.np/superadmin/login` | Platform sign-in | Live |
| `<slug>.anupguragain.com.np/t/<tableNo>` | `ram-khajaghar.anupguragain.com.np/t/05?k=<qr_token>` | Live |
| `<slug>.anupguragain.com.np/takeaway` | `ram-khajaghar.anupguragain.com.np/takeaway` | Live |
| `<slug>.anupguragain.com.np/admin` | `ram-khajaghar.anupguragain.com.np/admin` | Live |
| `<slug>.anupguragain.com.np/staff` | `ram-khajaghar.anupguragain.com.np/staff` | Live |
| `<slug>.anupguragain.com.np/payment/success/<billId>` | Gateway return | Live |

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
- Wildcard DNS (`*.anupguragain.com.np`) and wildcard TLS cover every tenant. A
  new restaurant needs **no** DNS record, certificate or proxy entry.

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
│                       starter_templates.py (the 3 packs), catalogs/
├── app/services/       images.py (WebP variants), provisioning.py (apply a pack)
├── alembic/versions/   9 linear migrations (head: c9e4a1b7d2f8)
├── tests/              pytest suite (44 tests; requires PostgreSQL)
├── seed.py             3 demo tenants + Superadmin (idempotent)
├── repair_menu_modifiers.py  per-item spice repair for old seeded menus
└── create_tenant.py    production bootstrap: one tenant + one owner
frontend/src/
├── App.tsx             customer, /staff/:slug, /admin/:slug, /payment/*
├── components/         shared UI including ProfileDialog & PasswordInput
├── lib/                api.ts (ApiError.code), tenantHost.ts, money.ts,
│                       datetime.ts, i18n.ts, branding.ts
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
| `POST /api/auth/login`, `GET/PATCH /api/auth/me` | Staff/owner login and profile update |
| `POST /api/auth/me/avatar`, `POST /api/auth/me/password` | Upload 256 px WebP avatar; change password (bumps token version) |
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
| `POST /api/admin/staff/{id}/password` | Admin reset for tenant staff passwords |
| `GET/PATCH /api/admin/r/{slug}/settings` | VAT, service charge, branding, gateway keys |
| `GET /api/admin/r/{slug}/analytics` (+ `.csv`) | Daily sales report |
| `GET /api/admin/subscription/status`, `POST …/renew` | Plan, state, ledger; renewal request |
| `POST /api/superadmin/auth/login`, `PATCH …/profile` | Superadmin login (`scope=superadmin`) and profile |
| `POST /api/superadmin/auth/avatar`, `POST …/password` | Superadmin 256 px WebP avatar and password change |
| `GET /api/superadmin/starter-templates` | The three packs and their defaults |
| `GET/POST /api/superadmin/restaurants` | Tenant list; create tenant + owner + first term (`template_code` provisions the pack) |
| `PATCH /api/superadmin/restaurants/{id}/status` | `manual_cutoff`, `is_active` |
| `POST /api/superadmin/restaurants/{id}/admin-password` | Dedicated Superadmin reset for tenant admin password |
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
`users` and `platform_admins` store `avatar_url` and token-version counters so
password changes or resets immediately invalidate older sessions.
`restaurant_tables.is_takeaway` marks the counter whose QR opens the takeaway
menu instead of a dine-in session.

Plans: `1M` रू1,500 · `3M` रू4,000 · `6M` रू7,500 · `1Y` रू14,000.
A term has `starts_at`, `ends_at` and `grace_ends_at` (default 3 days).
Superadmin `manual_cutoff` forces the tenant to `EXPIRED`.

## Current feature status

### Implemented & verified

| Area | State |
| --- | --- |
| Azure Container Apps production deployment + Cloudflare wildcard routing | Live (`tabletap.anupguragain.com.np`) |
| Docker Compose dev stack, env template, `/health` with DB probe | Working |
| 3-tenant seed with Nepali/English menus, bundled WebP photos, modifiers, tables, plans, ledger entries | Working (49 bundled dish photos) |
| Staff & Superadmin auth: JWT with `sub`, `restaurant_id`, `role`, `scope`, and token-version invalidation | Working |
| User profiles & avatars: 256 px WebP crop/resize (`/me/avatar`), password change, Admin→Staff & Superadmin→Admin resets | Working |
| Customer menu: diet filters, search, EN/नेपाली, Data Saver, dish drawer, per-item spice & modifiers, cart | Working |
| Ordering: server-side `Decimal` NPR pricing, frozen line snapshots, idempotency key, per-tenant numbering | Working |
| Offline: precached PWA shell, `NetworkFirst` menu cache (no auth/SSE caching), IndexedDB outbox | Working |
| Tables: create, deactivate, QR preview, SVG/PNG card download | Working |
| Bills: service charge, VAT, idempotent regeneration | Working |
| eSewa ePay v2 & Khalti ePayment: server-side verification/lookup adapters | Working (sandbox verified; live needs merchant keys) |
| Cash settlement with row locks (one payment per bill) | Working |
| Staff workspace: KDS (SSE + 10 s polling fallback), bills, tables, stock | Working |
| Owner console (same shell, extra tabs): menu, modifiers, team, settings, analytics, subscription | Working |
| Dish photo upload: JPEG/PNG/WebP → 320/640/960 WebP + blur placeholder | Working |
| Subscription gating: grace = read + settle only; expired = ordering and edits refused (`SUBSCRIPTION_*` codes) | Working |
| Admin **Subscription & Billing**: status, dates in Asia/Kathmandu, plan cards, renewal modal, ledger table | Working |
| Light / Dark / System theme with a compact toggle in every nav | Working |
| Superadmin console: overview, tenant table + create form, payments review with proof, password resets, demo handoff | Working |
| Host-based tenant resolution (`X-TableTap-Host`, `Host`, `/api/public/host-context`) | Live on `*.anupguragain.com.np` |
| Starter packs: 3 templates → 10 tables + TA counter, menu, add-ons, branding, billing defaults | Working |
| Backend test suite & clean Alembic history (`upgrade → downgrade → upgrade`) | 44 pytest tests passing; single head `c9e4a1b7d2f8` |

### Remaining backlog / future enhancements

| Area | State |
| --- | --- |
| Public landing page | `/` is a short platform entry page, not a full marketing site |
| Persistent Azure Files share for `/app/uploads` | Container-local on Azure until an Azure Files share (`UID 10001`) is mounted |
| Logo upload | Settings takes a logo URL; file-upload picker not added yet |
| Responsive image `srcset` | API returns `image_urls` (320/640/960); customer card uses `image_url` |
| Audit log, rate limiting, refunds, split bills, PAN/VAT invoice fields, RLS | Not built |
| Redis fan-out for SSE; multi-worker/multi-replica scaling | Single worker / single replica required for in-process SSE broker |

## Seed, test and migrate

```bash
# Seed (idempotent) and reset dev tenants
docker compose exec backend python seed.py

# Frontend checks
cd frontend && npm run typecheck && npm run build

# Backend tests: drops and recreates tabletap_test (44 tests)
docker compose exec -T \
  -e TEST_DATABASE_URL=postgresql+asyncpg://tabletap:tabletap_dev_password@db:5432/tabletap_test \
  -w /app backend python -m pytest -q

# Migrations (current head: c9e4a1b7d2f8)
docker compose exec backend alembic upgrade head
docker compose exec backend alembic check
```

## Configuration notes

- **Frontend origin** — Leave `VITE_API_BASE_URL` empty for the single-origin
  production image (`backend/Dockerfile.prod`), or set it to the public API
  origin for split Nginx deployments. Set `VITE_PLATFORM_DOMAIN=tabletap.anupguragain.com.np` (or base domain per `tenantHost.ts`).
- **CORS** — `BACKEND_CORS_ORIGINS` is an exact list. No wildcards.
- **Secrets** — `SECRET_KEY` must be 32+ characters and is rejected in
  production if it is the committed dev value. Gateway secrets are backend-only;
  never use a `VITE_` name for them.
- **Single worker** — Always run 1 Uvicorn worker (and 1 Azure replica) until an
  external SSE pub/sub broker is added.
- **Uploads** — `/media` (compressed proofs, legacy photos) and `/uploads`
  (256 px user avatars and 320/640/960 dish variants), owned by `UID 10001` in
  `backend/Dockerfile.prod`. Back both up with the database.
- **VPS stack** — `docker-compose.prod.yml` runs PostgreSQL and the API only on
  `127.0.0.1`, with Nginx serving the built frontend and proxying `/api`,
  `/media` and `/uploads`.

## License

Proprietary and confidential. No right to redistribute or resell is granted.
© TableTap.
