"""Application settings loaded from environment / .env file."""

import json
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Database ──
    database_url: str = "postgresql+asyncpg://promarket:promarket@localhost:5433/promarket"
    database_url_sync: str = ""

    # ── Redis Cache & Instance Identity ──
    redis_url: str = ""
    cache_ttl_seconds: int = 60
    instance_id: str = "promarket-api-1"

    # ── Firebase Admin ──
    firebase_project_id: str = ""
    firebase_client_email: str = ""
    firebase_private_key: str = ""

    # ── CORS ──
    cors_origins: list[str] = ["http://localhost:3000"]

    # ── SMS (self-hosted/open-source gateway) ──
    sms_gateway_url: str = ""
    sms_gateway_api_key: str = ""
    admin_phone_number: str = ""

    # ── Web Push (VAPID, no paid service) ──
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@promarket.dev"

    # ── Debug ──
    debug: bool = False

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, v: object) -> list[str]:
        """Support comma-separated strings, JSON lists, wildcards, or python lists."""
        if isinstance(v, str):
            v = v.strip()
            if not v:
                return ["*"]
            if v.startswith("[") and v.endswith("]"):
                try:
                    parsed = json.loads(v)
                    if isinstance(parsed, list):
                        return [str(o).strip() for o in parsed if str(o).strip()]
                except Exception:
                    pass
            return [o.strip() for o in v.split(",") if o.strip()]
        if isinstance(v, (list, tuple, set)):
            return [str(o).strip() for o in v if str(o).strip()]
        return ["http://localhost:3000"]

    @field_validator("firebase_private_key", mode="before")
    @classmethod
    def _unescape_newlines(cls, v: str) -> str:
        """Firebase private keys are often stored with literal \\n — convert them."""
        if isinstance(v, str):
            return v.replace("\\n", "\n")
        return v

    @field_validator("database_url", mode="before")
    @classmethod
    def _force_asyncpg_driver(cls, v: str) -> str:
        """Ensure postgresql+asyncpg driver, convert sslmode, and strip incompatible pooler params.

        Handles Supabase, Neon, and Prisma connection strings seamlessly.
        """
        if not isinstance(v, str):
            return v
        if v.startswith("postgres://"):
            v = v.replace("postgres://", "postgresql+asyncpg://", 1)
        elif v.startswith("postgresql://"):
            v = v.replace("postgresql://", "postgresql+asyncpg://", 1)

        parts = urlsplit(v)
        allowed_params = {
            "ssl",
            "command_timeout",
            "statement_cache_size",
            "max_cached_statement_lifetime",
            "max_cacheable_statement_size",
            "server_settings",
        }
        new_query = []
        for k, val in parse_qsl(parts.query):
            if k == "sslmode":
                # asyncpg uses ssl=... instead of sslmode=...
                new_query.append(("ssl", val))
            elif k in allowed_params:
                new_query.append((k, val))
        return urlunsplit(parts._replace(query=urlencode(new_query)))

    @model_validator(mode="after")
    def _derive_sync_database_url(self) -> "Settings":
        """Automatically derive database_url_sync from database_url if not provided."""
        if not self.database_url_sync and self.database_url:
            self.database_url_sync = self.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
        return self


settings = Settings()
