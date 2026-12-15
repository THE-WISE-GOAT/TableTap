"""Application settings, loaded from the environment (and .env in dev)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Committed on purpose and used by the dev/test defaults. Outside development
# and test it must never reach a running process.
DEV_SECRET_KEY = "dev-only-insecure-secret-key-change-before-any-deployment"
MIN_SECRET_KEY_LENGTH = 32
# Environments where the placeholder key is still convenient (local dev, tests).
_DEV_ENVS = {"development", "dev", "test", "testing"}


class Settings(BaseSettings):
    """Single source of truth for configuration.

    Reads process environment first, then ``.env`` in the current directory or
    the repository root, so both Docker Compose and a manual ``uvicorn`` run
    pick up the same file.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application --------------------------------------------------------
    env: str = "development"
    app_name: str = "TableTap"
    secret_key: str = DEV_SECRET_KEY
    # Host-facing origins. They match the ports docker-compose.yml publishes
    # (Vite 15174, API 18001); set them to the public domain in production.
    public_base_url: str = "http://localhost:15174"
    api_base_url: str = "http://localhost:18001"
    backend_cors_origins: str = "http://localhost:15174,http://127.0.0.1:15174"
    log_level: str = "INFO"
    # Local disk for uploaded dish photos (served at /media). Swap for object
    # storage in production; the API only ever stores the resulting URL.
    media_root: str = "media"
    # Responsive menu photos (320/640/960 WebP) are served at /uploads with an
    # immutable cache header. In Docker this is a mounted volume.
    uploads_root: str = "uploads"
    # Built SPA copied into the production image. Empty means "API only" (dev,
    # where Vite serves the app). When present, FastAPI serves the app shell and
    # falls back to index.html for client-side routes such as /t/5 and /admin.
    frontend_dist: str = "frontend_dist"

    # --- Auth ---------------------------------------------------------------
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    customer_session_expire_minutes: int = 180

    # --- Database -----------------------------------------------------------
    # The host-published port of the Compose database. Inside Compose this is
    # overridden with `db:5432` (see docker-compose.yml).
    database_url: str = (
        "postgresql+asyncpg://tabletap:tabletap_dev_password@localhost:55432/tabletap"
    )
    db_echo: bool = False
    # Azure Database for PostgreSQL requires TLS. Enable with DB_SSL=true in
    # production; asyncpg verifies the server certificate against the system
    # CA bundle (ca-certificates is installed in the production image).
    db_ssl: bool = False
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # --- Payments -----------------------------------------------------------
    esewa_env: str = "sandbox"
    esewa_product_code: str = "EPAYTEST"
    esewa_secret_key: str = "8gBm/:&EnhH.1/q"
    esewa_form_url: str = (
        "https://rc-epay.esewa.com.np/api/epay/main/v2/form"
    )
    esewa_status_url: str = (
        "https://rc.esewa.com.np/api/epay/transaction/status/"
    )

    khalti_env: str = "sandbox"
    khalti_base_url: str = "https://dev.khalti.com/api/v2"
    khalti_secret_key: str = ""

    payment_success_url: str = "http://localhost:15174/payment/success"
    payment_failure_url: str = "http://localhost:15174/payment/failure"
    # A gateway attempt younger than this blocks a second checkout outright;
    # an older PENDING attempt is reconciled with the gateway before it may be
    # superseded (see ``billing._guard_gateway_attempt``).
    gateway_attempt_ttl_seconds: int = 120

    # --- Tenancy ------------------------------------------------------------
    default_timezone: str = "Asia/Kathmandu"
    default_currency: str = "NPR"
    default_vat_percent: float = 13.0

    # --- SaaS subscriptions -------------------------------------------------
    # Days after a paid term in which a restaurant keeps read access and can
    # still settle open tables, but cannot take new orders.
    saas_grace_days: int = 3

    # --- Public hostnames ---------------------------------------------------
    # One wildcard certificate covers every tenant: <slug>.<platform_domain>
    # resolves to that restaurant with no per-tenant DNS or Nginx entry.
    platform_domain: str = "anupguragain.com.np"
    platform_host: str = "tabletap.anupguragain.com.np"
    # Bootstrap operator seeded by ``seed.py``. Change these outside dev.
    superadmin_email: str = "superadmin@tabletap.test"
    superadmin_password: str = "SuperAdmin@123"
    superadmin_name: str = "TableTap Superadmin"

    @field_validator("secret_key")
    @classmethod
    def _reject_empty_secret(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("SECRET_KEY must not be empty")
        return value

    @model_validator(mode="after")
    def _require_strong_secret_outside_development(self) -> "Settings":
        """Refuse the committed dev key (or a short key) in production.

        ``settings`` is instantiated at import time, so this fails the process
        at startup: the API cannot sign production JWTs with a key that is in
        the repository or short enough to brute-force.
        """
        if self.env.strip().lower() in _DEV_ENVS:
            return self
        if self.secret_key.strip() == DEV_SECRET_KEY:
            raise ValueError(
                "SECRET_KEY is the public development default; set a unique key "
                f"of at least {MIN_SECRET_KEY_LENGTH} characters outside "
                "development/testing"
            )
        if len(self.secret_key.strip()) < MIN_SECRET_KEY_LENGTH:
            raise ValueError(
                f"SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} characters "
                "outside development/testing"
            )
        return self

    @property
    def cors_origins(self) -> list[str]:
        """Parse the comma-separated CORS allow-list."""
        return [origin.strip() for origin in self.backend_cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.env.lower() in {"production", "prod"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
