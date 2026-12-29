"""Centralized environment-based configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnvironment = Literal["development", "staging", "production", "test"]


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = Field(default="Acadly API", description="Public API display name")
    app_env: AppEnvironment = Field(default="development", description="Runtime environment")
    app_debug: bool = Field(default=False, description="Enable debug mode (never true in prod)")
    app_version: str = Field(default="0.1.0", description="Semantic API version")
    api_v1_prefix: str = Field(default="/api/v1", description="Base prefix for API v1 routes")
    log_level: str = Field(default="INFO", description="Root logging level")

    # Security / CORS
    cors_allowed_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        description="Comma-separated explicit CORS origin allowlist",
    )

    # Database (single PostgreSQL database; schema introduced in Phase 2)
    database_url: str | None = Field(
        default=None,
        description="PostgreSQL SQLAlchemy connection URL",
    )
    db_echo: bool = Field(default=False, description="Log SQL statements")
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=50)

    # AWS placeholders (configured in deployment environments)
    aws_region: str = Field(default="us-east-1")
    aws_s3_bucket: str | None = Field(default=None)
    aws_kms_key_id: str | None = Field(default=None)
    aws_secrets_manager_secret_name: str | None = Field(default=None)
    cloudwatch_log_group: str = Field(default="/acadly/backend/dev")

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if normalized not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(allowed)}")
        return normalized

    @field_validator("api_v1_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith("/"):
            cleaned = f"/{cleaned}"
        return cleaned

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [
            origin.strip().rstrip("/")
            for origin in self.cors_allowed_origins.split(",")
            if origin.strip()
        ]
        if self.app_env == "production" and "*" in origins:
            raise ValueError("Wildcard CORS origin '*' is forbidden in production.")
        return origins

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def database_configured(self) -> bool:
        return bool(self.database_url and self.database_url.strip())

    @property
    def docs_url(self) -> str | None:
        return None if self.is_production else "/docs"

    @property
    def redoc_url(self) -> str | None:
        return None if self.is_production else "/redoc"

    @property
    def openapi_url(self) -> str | None:
        return None if self.is_production else "/openapi.json"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
