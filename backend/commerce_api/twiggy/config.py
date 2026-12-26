"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/twiggy"
    secret_key: str = "dev-secret-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440
    mcp_server_url: str = "http://localhost:8001"
    debug: bool = False

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize Neon/Supabase/Render Postgres URLs for SQLAlchemy + asyncpg."""
        if not isinstance(value, str):
            return value

        url = value.strip()
        if url.startswith("postgres://"):
            url = "postgresql+asyncpg://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+asyncpg://" + url[len("postgresql://"):]

        if not url.startswith("postgresql+asyncpg://"):
            return url

        parts = urlsplit(url)
        query_items = parse_qsl(parts.query, keep_blank_values=True)
        filtered = []
        has_ssl = any(k == "ssl" for k, _ in query_items)

        for key, val in query_items:
            if key == "channel_binding":
                continue
            if key == "sslmode":
                if not has_ssl and val.lower() in {"require", "verify-ca", "verify-full"}:
                    filtered.append(("ssl", "require"))
                    has_ssl = True
                elif not has_ssl and val.lower() == "disable":
                    filtered.append(("ssl", "disable"))
                    has_ssl = True
                continue
            filtered.append((key, val))

        return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(filtered), parts.fragment))


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()