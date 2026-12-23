"""Environment-based configuration. No secrets live in source code."""
from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    app_name: str = "Community Story Hub"
    environment: Literal["development", "testing", "production"] = "development"
    api_prefix: str = "/api/v1"

    # Database
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "community_story_hub"

    # Security (SECRET_KEY has no default on purpose: the app refuses to start without it)
    secret_key: str = Field(min_length=32)
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(60, ge=1)
    email_verification_expire_hours: int = Field(24, ge=1)
    require_email_verification: bool = False
    refresh_token_expire_days: int = Field(30, ge=1, le=365)
    auth_rate_limit_per_minute: int = Field(10, ge=1, le=1000)
    cors_origins: list[str] = Field(default_factory=list)

    # Email
    email_backend: Literal["console", "smtp", "memory"] = "console"
    email_verification_url: str = "http://localhost:8000/verify-email"
    email_from: str = "no-reply@communitystoryhub.local"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True

    # Media
    upload_dir: str = "uploads"
    media_url_prefix: str = "/media"
    max_image_bytes: int = 5 * 1024 * 1024
    max_image_pixels: int = 40_000_000

    @model_validator(mode="after")
    def _validate_combinations(self) -> "Settings":
        if self.environment == "production" and "change-me" in self.secret_key.lower():
            raise ValueError("SECRET_KEY must be changed in production.")
        if self.environment == "production" and self.email_backend != "smtp":
            raise ValueError("Production requires EMAIL_BACKEND=smtp; console and memory are development-only.")
        if self.email_backend == "smtp" and not self.smtp_host:
            raise ValueError("SMTP_HOST is required when EMAIL_BACKEND=smtp.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
