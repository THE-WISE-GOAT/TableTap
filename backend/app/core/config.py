"""Application settings, loaded from the environment (and .env in dev)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    secret_key: str = "dev-only-insecure-secret-key-change-before-any-deployment"
    public_base_url: str = "http://localhost:5173"
    api_base_url: str = "http://localhost:8000"
    backend_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"
    # Local disk for uploaded dish photos (served at /media). Swap for object
    # storage in production; the API only ever stores the resulting URL.
    media_root: str = "media"

    # --- Auth ---------------------------------------------------------------
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    customer_session_expire_minutes: int = 180

    # --- Database -----------------------------------------------------------
    database_url: str = (
        "postgresql+asyncpg://tabletap:tabletap_dev_password@localhost:5432/tabletap"
    )
    db_echo: bool = False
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

    payment_success_url: str = "http://localhost:5173/payment/success"
    payment_failure_url: str = "http://localhost:5173/payment/failure"

    # --- Tenancy ------------------------------------------------------------
    default_timezone: str = "Asia/Kathmandu"
    default_currency: str = "NPR"
    default_vat_percent: float = 13.0

    @field_validator("secret_key")
    @classmethod
    def _reject_empty_secret(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("SECRET_KEY must not be empty")
        return value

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
