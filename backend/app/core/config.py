from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_name: str = "LeadPilot AI API"
    app_secret_key: str = Field(default="dev-app-secret-key-change-in-production-32chars")
    database_url: str = Field(
        default="postgresql+psycopg://postgres.YOUR_PROJECT_REF:YOUR_DB_PASSWORD@aws-0-us-east-1.pooler.supabase.com:6543/postgres?sslmode=require"
    )
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_service_role_key: str | None = None
    redis_url: str | None = None

    jwt_secret_key: str = Field(default="dev-jwt-secret-key-change-in-production-32chars")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 14

    ai_provider: Literal["openai", "gemini", "none"] = "gemini"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-flash-lite-latest"
    gemini_project_id: str | None = None

    instagram_app_id: str | None = None
    instagram_app_secret: str | None = None
    instagram_verify_token: str | None = None
    instagram_access_token: str | None = None

    website_webhook_secret: str | None = None

    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str = "http://localhost:8000/api/v1/integrations/google-calendar/callback"
    google_token_encryption_key: str | None = None

    email_provider: Literal["smtp", "resend", "none"] = "none"
    email_from_address: str | None = None
    email_from_name: str = "LeadPilot AI"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = True
    resend_api_key: str | None = None

    microsoft_client_id: str | None = None
    microsoft_client_secret: str | None = None

    frontend_origin: str = "http://localhost:5173"
    allow_initial_admin_register: bool = True
    rate_limit_per_minute: int = 120
    request_timeout_seconds: int = 30

    @field_validator("redis_url", mode="before")
    @classmethod
    def normalize_optional_redis_url(cls, v: str | None) -> str | None:
        if v is None or not str(v).strip():
            return None
        return str(v).strip()

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        url = v.strip()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://") :]

        lower_url = url.lower()
        if ("supabase.co" in lower_url or "supabase.com" in lower_url) and "sslmode=" not in lower_url:
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}sslmode=require"
        return url

    @field_validator("app_secret_key", "jwt_secret_key")
    @classmethod
    def validate_secrets_in_prod(cls, v: str, info) -> str:
        if not v or len(v) < 16:
            raise ValueError(f"{info.field_name} must be at least 16 characters")
        return v

    @property
    def is_supabase_pooler(self) -> bool:
        lower_url = self.database_url.lower()
        return "pooler.supabase.com" in lower_url or ":6543/" in lower_url

    @property
    def is_supabase_configured(self) -> bool:
        lower_url = self.database_url.lower()
        return bool(self.supabase_url or "supabase.co" in lower_url or "supabase.com" in lower_url)

    @property
    def cors_origins(self) -> list[str]:
        origins = [o.strip() for o in self.frontend_origin.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def is_instagram_configured(self) -> bool:
        return bool(
            self.instagram_app_id and self.instagram_app_secret and self.instagram_verify_token
        )

    @property
    def is_website_webhook_configured(self) -> bool:
        return bool(self.website_webhook_secret)

    @property
    def is_google_calendar_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def is_email_configured(self) -> bool:
        if self.email_provider == "smtp":
            return bool(self.smtp_host and self.email_from_address)
        if self.email_provider == "resend":
            return bool(self.resend_api_key and self.email_from_address)
        return False

    @property
    def is_microsoft_teams_configured(self) -> bool:
        return bool(self.microsoft_client_id and self.microsoft_client_secret)


@lru_cache
def get_settings() -> Settings:
    return Settings()
