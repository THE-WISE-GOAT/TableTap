#!/bin/sh
# Production entrypoint: wait for PostgreSQL, apply migrations, optionally
# bootstrap the platform admin, then run the API. Migrations always run before
# the process starts, so a fresh database and a new revision converge.
set -eu

PORT="${PORT:-3000}"
MIGRATION_ATTEMPTS="${MIGRATION_ATTEMPTS:-10}"

echo "TableTap starting (env=${ENV:-production}, port=${PORT}, db_ssl=${DB_SSL:-false})"

attempt=1
while [ "$attempt" -le "$MIGRATION_ATTEMPTS" ]; do
  if alembic upgrade head; then
    echo "Database schema is up to date."
    break
  fi
  if [ "$attempt" -eq "$MIGRATION_ATTEMPTS" ]; then
    echo "Migrations failed after ${MIGRATION_ATTEMPTS} attempts; refusing to start." >&2
    exit 1
  fi
  echo "Migration attempt ${attempt} failed; retrying in 5s…" >&2
  attempt=$((attempt + 1))
  sleep 5
done

if [ "${BOOTSTRAP_SUPERADMIN:-false}" = "true" ]; then
  python bootstrap_superadmin.py
fi

# Staging/demo only. Never set this on the public production revision: it
# creates the three demo restaurants and their known demo logins.
if [ "${SEED_DEMO:-false}" = "true" ]; then
  echo "SEED_DEMO=true: loading demo tenants (staging only)."
  python seed.py
fi

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "$PORT" \
  --proxy-headers \
  --forwarded-allow-ips="*" \
  --no-server-header \
  --timeout-keep-alive 30
