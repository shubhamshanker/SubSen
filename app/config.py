"""Application configuration using pydantic settings."""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Base application settings loaded from environment/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="allow",
    )

    app_url: AnyHttpUrl = Field(..., alias="APP_URL")
    environment: str = Field(default="development", alias="ENVIRONMENT")

    api_v1_prefix: str = Field(default="/api/v1", alias="API_V1_PREFIX")
    project_name: str = Field(default="Email Subscription Parser", alias="PROJECT_NAME")
    version: str = Field(default="1.0.0", alias="VERSION")

    secret_key: str = Field(..., alias="SECRET_KEY")
    algorithm: str = Field(default="HS256", alias="ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")

    supabase_url: AnyHttpUrl = Field(..., alias="NEXT_PUBLIC_SUPABASE_URL")
    supabase_anon_key: str = Field(..., alias="NEXT_PUBLIC_SUPABASE_ANON_KEY")
    supabase_service_role_key: str = Field(..., alias="SUPABASE_SERVICE_ROLE_KEY")
    supabase_jwt_secret: str = Field(..., alias="SUPABASE_JWT_SECRET")

    google_client_id: str = Field(..., alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(..., alias="GOOGLE_CLIENT_SECRET")
    gmail_redirect_uri: AnyHttpUrl = Field(..., alias="GMAIL_REDIRECT_URI")

    stripe_secret_key: str = Field(..., alias="STRIPE_SECRET_KEY")
    stripe_webhook_secret: str = Field(..., alias="STRIPE_WEBHOOK_SECRET")

    resend_api_key: str = Field(..., alias="RESEND_API_KEY")

    password_reset_redirect_url: AnyHttpUrl | None = Field(
        default=None,
        alias="PASSWORD_RESET_REDIRECT_URL",
    )

    frontend_url: AnyHttpUrl = Field(default="http://localhost:8080", alias="FRONTEND_APP_URL")

    redis_host: str = Field(default="localhost", alias="REDIS_HOST")
    redis_port: int = Field(default=6379, alias="REDIS_PORT")

    allowed_origins: str = Field(default="http://localhost:3000,http://localhost:8000", alias="ALLOWED_ORIGINS")
    allowed_origin_regex: Optional[str] = Field(default=None, alias="ALLOWED_ORIGIN_REGEX")

    @property
    def allowed_origins_list(self) -> list[str]:
        """Return allowed origins as list."""

        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""

    return Settings()


settings = get_settings()
