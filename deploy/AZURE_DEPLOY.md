# Deploy TableTap to Azure Container Apps + Cloudflare

This is the production runbook for `anupguragain.com.np`.

- **Registry:** `slinkregistry2026` (reuse an existing one).
- **Database:** Azure Database for PostgreSQL Flexible Server `slinks-db`, database `tabletap`, TLS required.
- **Compute:** one Container App, one image that serves the React app **and** the
  FastAPI `/api` routes on port **3000**.
- **Edge:** Cloudflare Worker routes `tabletap.anupguragain.com.np/*` and
  `*.anupguragain.com.np/*` to the Container App and forwards the public host in
  `X-TableTap-Host`.

The container runs `alembic upgrade head` before `uvicorn`. It refuses to start
if migrations keep failing. It never seeds demo restaurants in production; it
creates only the platform Superadmin when `BOOTSTRAP_SUPERADMIN=true`.

---

## 0. Set variables

```bash
export SUBSCRIPTION="<your-azure-subscription-id>"
export RG="<resource-group-that-owns-slinks-db-and-acr>"
export LOCATION="southeastasia"          # or the location of slinks-db
export ACR="slinkregistry2026"
export PG_SERVER="slinks-db"
export PG_DB="tabletap"
export APP="tabletap-app"
export ACA_ENV="tabletap-env"
export TAG="$(date +%Y%m%d%H%M)"
export PUBLIC_HOST="tabletap.anupguragain.com.np"
export IMAGE="$ACR.azurecr.io/tabletap:$TAG"

az account set --subscription "$SUBSCRIPTION"
```

Find the resource group and the PostgreSQL login if you do not know them:

```bash
az postgres flexible-server list \
  --query "[?name=='$PG_SERVER'].{rg:resourceGroup,fqdn:fullyQualifiedDomainName,admin:administratorLogin,version:version,location:location}" \
  -o table

az acr list --query "[?name=='$ACR'].{rg:resourceGroup,loginServer:loginServer}" -o table
```

Use the `rg` values above for `$RG`.

---

## 1. Database: SSL, firewall, schema

Allow Azure services to reach PostgreSQL (or use a private endpoint/VNet — the
same firewall rule is not needed there):

```bash
az postgres flexible-server firewall-rule create \
  --resource-group "$RG" --name "$PG_SERVER" \
  --rule-name AllowAzureServices \
  --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0
```

Create the `tabletap` database if it is not there yet (the second command is a
no-op error when it already exists):

```bash
az postgres flexible-server db show -g "$RG" -s "$PG_SERVER" -d "$PG_DB" \
  || az postgres flexible-server db create -g "$RG" -s "$PG_SERVER" -d "$PG_DB"
```

Require TLS on the server (it is on by default; this makes it explicit):

```bash
az postgres flexible-server parameter set \
  --resource-group "$RG" --server-name "$PG_SERVER" \
  --name require_secure_transport --value on
```

Read the admin login and password. Use the password you already have for
`slinks-db`; do not put it in shell history.

```bash
export PG_ADMIN="$(az postgres flexible-server show -g "$RG" -n "$PG_SERVER" --query administratorLogin -o tsv)"
read -rsp "PostgreSQL password for $PG_ADMIN: " PG_PASSWORD; echo
export PG_PASSWORD_ENC="$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1],safe=""))' "$PG_PASSWORD")"
export DATABASE_URL="postgresql+asyncpg://$PG_ADMIN:$PG_PASSWORD_ENC@$PG_SERVER.postgres.database.azure.com:5432/$PG_DB"
```

Check TLS and the database before deploying:

```bash
PGPASSWORD="$PG_PASSWORD" psql \
  "host=$PG_SERVER.postgres.database.azure.com port=5432 dbname=$PG_DB user=$PG_ADMIN sslmode=require" \
  -c "select current_database(), version();"
```

Migrations are applied by the container entrypoint. To apply them by hand from
a laptop (optional):

```bash
cd backend
DATABASE_URL="$DATABASE_URL" DB_SSL=true alembic upgrade head
```

---

## 2. Build and push the image to ACR

Run from the repository root. `backend/Dockerfile.prod` builds the SPA with
Node 22 and copies `frontend/dist` into the Python image.

```bash
az acr build \
  --registry "$ACR" \
  --image "tabletap:$TAG" \
  --file backend/Dockerfile.prod \
  .
```

If ACR admin user is disabled (recommended), attach the Container App's managed
identity instead of registry credentials. The quick path below uses admin
credentials; rotate them after the first deploy.

```bash
export ACR_USER="$(az acr credential show -n "$ACR" --query username -o tsv)"
export ACR_PASS="$(az acr credential show -n "$ACR" --query 'passwords[0].value' -o tsv)"
```

---

## 3. Create the Container Apps environment

```bash
az containerapp env create \
  --resource-group "$RG" \
  --name "$ACA_ENV" \
  --location "$LOCATION"
```

Generate the two secrets. `SECRET_KEY` must be at least 32 random characters.

```bash
export SECRET_KEY="$(python3 -c 'import secrets;print(secrets.token_urlsafe(48))')"
read -rsp "Superadmin password (12+ characters, not SuperAdmin@123): " SUPERADMIN_PASSWORD; echo
export SUPERADMIN_EMAIL="admin@anupguragain.com.np"
```

---

## 4. Deploy the Container App

```bash
az containerapp create \
  --resource-group "$RG" \
  --name "$APP" \
  --environment "$ACA_ENV" \
  --image "$IMAGE" \
  --target-port 3000 \
  --ingress external \
  --transport auto \
  --min-replicas 1 \
  --max-replicas 3 \
  --cpu 1.0 --memory 2.0Gi \
  --registry-server "$ACR.azurecr.io" \
  --registry-username "$ACR_USER" \
  --registry-password "$ACR_PASS" \
  --secrets \
    database-url="$DATABASE_URL" \
    secret-key="$SECRET_KEY" \
    superadmin-password="$SUPERADMIN_PASSWORD" \
  --env-vars \
    ENV=production \
    PORT=3000 \
    DB_SSL=true \
    DATABASE_URL=secretref:database-url \
    SECRET_KEY=secretref:secret-key \
    PUBLIC_BASE_URL="https://$PUBLIC_HOST" \
    API_BASE_URL="https://$PUBLIC_HOST" \
    BACKEND_CORS_ORIGINS="https://$PUBLIC_HOST" \
    PLATFORM_DOMAIN="anupguragain.com.np" \
    PLATFORM_HOST="$PUBLIC_HOST" \
    SUPERADMIN_EMAIL="$SUPERADMIN_EMAIL" \
    SUPERADMIN_PASSWORD=secretref:superadmin-password \
    SUPERADMIN_NAME="TableTap Superadmin" \
    BOOTSTRAP_SUPERADMIN=true \
    MIGRATION_ATTEMPTS=10 \
    ESEWA_ENV=production \
    ESEWA_FORM_URL="https://epay.esewa.com.np/api/epay/main/v2/form" \
    ESEWA_STATUS_URL="https://esewa.com.np/api/epay/transaction/status/" \
    KHALTI_ENV=production \
    KHALTI_BASE_URL="https://khalti.com/api/v2" \
    PAYMENT_SUCCESS_URL="https://$PUBLIC_HOST/payment/success" \
    PAYMENT_FAILURE_URL="https://$PUBLIC_HOST/payment/failure"
```

Set the payment URLs and gateway URLs above explicitly. Their defaults are
`http://localhost:15174/...` (dev only): with the defaults, a diner returning
from eSewa or Khalti lands on their own machine's localhost. The `.env.example`
gateway values also point at the **sandbox**; if you copy them into production, real diners are sent
to the test gateway. The platform sandbox keys are ignored when `ENV=production`,
so each restaurant must have its own eSewa product code + secret or Khalti
secret in **Admin → Settings**.

Get the FQDN:

```bash
export ACA_FQDN="$(az containerapp show -g "$RG" -n "$APP" --query properties.configuration.ingress.fqdn -o tsv)"
echo "https://$ACA_FQDN"
```

Smoke-test the container before touching DNS:

```bash
curl -fsS "https://$ACA_FQDN/health"
curl -fsS -o /dev/null -w "%{http_code}\n" "https://$ACA_FQDN/"
curl -fsS -H "X-TableTap-Host: $PUBLIC_HOST" "https://$ACA_FQDN/api/public/host-context"
```

Logs (migrations, startup, errors):

```bash
az containerapp logs show -g "$RG" -n "$APP" --follow
```

### Later releases

```bash
az acr build --registry "$ACR" --image "tabletap:$TAG" --file backend/Dockerfile.prod .
az containerapp update -g "$RG" -n "$APP" --image "$IMAGE"
```

Migrations run on every new revision. Keep `min-replicas 1` during a release so
one revision stays healthy while the new one starts. Do not run several
replicas through a migration at the same moment: scale to one replica for the
release, confirm `/health`, then raise `--max-replicas`.

---

## 5. Cloudflare Worker and DNS

The Worker lives in `deploy/cloudflare-worker/`.

1. Point the Worker at the app FQDN:

   ```bash
   cd deploy/cloudflare-worker
   npx wrangler deploy --var ORIGIN:"https://$ACA_FQDN"
   ```

   `wrangler.toml` already declares both routes. The Worker forwards
   `X-TableTap-Host` and never lets Azure's hostname mask the tenant.

2. DNS must exist and be proxied (orange cloud):

   | Name | Type | Content | Proxy |
   | --- | --- | --- | --- |
   | `tabletap` | A | `192.0.2.1` (placeholder) | Proxied |
   | `*` | A | `192.0.2.1` (placeholder) | Proxied |

   With Workers routes the placeholder address is not used; Cloudflare answers
   at the edge. Keep the wildcard **DNS-only grey cloud off** so the Worker and
   Universal SSL apply to tenant hosts.

3. Set **SSL/TLS → Overview → Full (strict)**. Universal SSL covers
   `anupguragain.com.np` and one-level `*.anupguragain.com.np` hosts.

4. If the zone uses a custom certificate or Advanced Certificate Manager,
   include `*.anupguragain.com.np` before switching the wildcard to proxied.

---

## 6. Production smoke tests

```bash
export BASE="https://$PUBLIC_HOST"

# App shell (one container serves React + API)
for path in / /t/5 /takeaway /admin /staff; do
  printf "%-10s " "$path"
  curl -fsS -o /tmp/tt-page -w "%{http_code} %{content_type}\n" "$BASE$path"
  grep -q '<div id="root">' /tmp/tt-page || echo "  missing app shell"
done

# API and database over TLS (health returns {"database":"ok"})
curl -fsS "$BASE/health"; echo

# Platform host resolution
curl -fsS "$BASE/api/public/host-context"; echo

# Tenant host resolution through the wildcard route
curl -fsS "https://himalayan-spice.anupguragain.com.np/api/public/host-context"; echo

# Security headers from the Worker
curl -sI "$BASE/" | grep -iE 'strict-transport-security|x-content-type-options'

# Static photo and PWA assets
curl -fsS -o /dev/null -w "photo %{http_code}\n" "$BASE/assets/menu/thakali-chicken.webp"
curl -fsS -o /dev/null -w "manifest %{http_code}\n" "$BASE/manifest.webmanifest"
```

Expected:

- `/`, `/t/5`, `/takeaway`, `/admin`, `/staff` → `200`, `text/html`, contain `<div id="root">`.
  A table route without `?k=` shows the “scan the QR” prompt; that is correct.
- `/health` → `{"status":"ok",...,"database":"ok"}`.
- `host-context` on `tabletap.*` → `"mode":"platform"`.
- `host-context` on `himalayan-spice.*` → `"mode":"tenant"` and the restaurant.
- `/assets/menu/*.webp` and the PWA manifest → `200`.

If a check fails:

```bash
az containerapp logs show -g "$RG" -n "$APP" --tail 100
curl -s "https://$ACA_FQDN/health"
```

A 502 from Cloudflare means the container is not listening on `PORT=3000` or the
revision is unhealthy; check the log for `Migrations failed` first.

---

## 7. Cutover notes

- **Secrets:** `DATABASE_URL`, `SECRET_KEY` and `SUPERADMIN_PASSWORD` live in
  Container App secrets. Rotate the ACR admin password or switch to managed
  identity after the first deploy.
- **Demo data:** never run `seed.py` against production. If demo tenants are
  needed on staging, set `SEED_DEMO=true` in that environment only (the image
  does not run it automatically).
- **Uploads:** `/app/uploads` is container-local and disappears with the
  revision. Mount Azure Files at `/app/uploads` before accepting real menu photo
  uploads, or move uploads to Blob Storage. The API runs as UID `10001`; give the
  mounted share that owner (or group-write) or photo uploads fail with a
  permission error.
- **Scale:** start with 1 replica. SQLAlchemy pooling is per process; if you
  raise replicas, keep `DB_POOL_SIZE` modest so the server connection limit is
  not exhausted.
