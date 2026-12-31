"""Centralized environment-based configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnvironment = Literal["development", "staging", "production", "test"]
EmailProvider = Literal["console", "smtp"]
DbPoolMode = Literal["queue", "null"]


def normalize_database_url(value: str | None) -> str | None:
    """Normalize postgres:// and postgresql:// URIs to psycopg 3 (postgresql+psycopg://).

    Preserves all query parameters (e.g. sslmode=require). Never logs URLs or credentials.
    """
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    lower = cleaned.lower()
    if lower.startswith("postgres://"):
        return f"postgresql+psycopg://{cleaned[len('postgres://'):]}"
    if lower.startswith("postgresql://"):
        return f"postgresql+psycopg://{cleaned[len('postgresql://'):]}"
    return cleaned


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
    app_version: str = Field(default="1.0.0", description="Semantic API version")
    api_v1_prefix: str = Field(default="/api/v1", description="Base prefix for API v1 routes")
    log_level: str = Field(default="INFO", description="Root logging level")
    frontend_url: str = Field(
        default="http://localhost:3000",
        description="Public frontend base URL for email and OAuth links",
    )

    # Security / CORS
    cors_allowed_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        description="Comma-separated explicit CORS origin allowlist",
    )

    # Database (single PostgreSQL database)
    database_url: str | None = Field(
        default=None,
        description="PostgreSQL SQLAlchemy connection URL (runtime; supports Supavisor 6543)",
    )
    alembic_database_url: str | None = Field(
        default=None,
        description="Optional direct/session PostgreSQL URL for Alembic DDL migrations (port 5432)",
    )
    db_echo: bool = Field(default=False, description="Log SQL statements")
    db_pool_mode: DbPoolMode = Field(
        default="queue",
        description="SQLAlchemy pool mode: 'queue' (long-running) or 'null' (serverless)",
    )
    db_disable_prepared_statements: bool = Field(
        default=False,
        description="Pass prepare_threshold=None to psycopg 3 for Supavisor transaction pooling",
    )
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=50)
    db_pool_timeout_seconds: int = Field(default=30, ge=5, le=120)
    db_pool_recycle_seconds: int = Field(
        default=1800,
        ge=60,
        le=7200,
        description="Recycle pooled connections to prevent stale RDS/NAT sockets",
    )

    # JWT & Session Security
    # In production, JWT_SECRET_KEY MUST be provided via environment / Secrets Manager.
    jwt_secret_key: str | None = Field(
        default=None,
        description="Secret key for signing JWT access tokens and OAuth state cookies",
    )
    jwt_algorithm: str = Field(default="HS256")
    jwt_issuer: str = Field(default="acadly-api")
    jwt_audience: str = Field(default="acadly-web")
    access_token_expire_minutes: int = Field(default=15, ge=1, le=120)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=60)
    email_verification_expire_hours: int = Field(default=24, ge=1, le=168)
    password_reset_expire_minutes: int = Field(default=30, ge=5, le=240)
    max_failed_login_attempts: int = Field(default=5, ge=3, le=20)
    account_lockout_minutes: int = Field(default=15, ge=1, le=120)

    # Cookies
    cookie_domain: str | None = Field(default=None)
    cookie_samesite: Literal["lax", "strict", "none"] = Field(default="lax")
    cookie_secure: bool | None = Field(
        default=None,
        description="Defaults to True in production/staging and False in local dev/test",
    )
    access_cookie_name: str = Field(default="acadly_access_token")
    refresh_cookie_name: str = Field(default="acadly_refresh_token")
    csrf_cookie_name: str = Field(default="acadly_csrf_token")
    oauth_state_cookie_name: str = Field(default="acadly_oauth_state")

    # Rate Limiting
    rate_limit_login_max: int = Field(default=5, ge=1)
    rate_limit_login_window_seconds: int = Field(default=60, ge=1)
    rate_limit_register_max: int = Field(default=5, ge=1)
    rate_limit_register_window_seconds: int = Field(default=60, ge=1)
    rate_limit_password_reset_max: int = Field(default=5, ge=1)
    rate_limit_password_reset_window_seconds: int = Field(default=300, ge=1)
    rate_limit_resend_verification_max: int = Field(default=3, ge=1)
    rate_limit_resend_verification_window_seconds: int = Field(default=300, ge=1)
    rate_limit_verify_email_max: int = Field(default=10, ge=1)
    rate_limit_verify_email_window_seconds: int = Field(default=60, ge=1)
    rate_limit_oauth_callback_max: int = Field(default=10, ge=1)
    rate_limit_oauth_callback_window_seconds: int = Field(default=60, ge=1)
    rate_limit_media_upload_max: int = Field(default=20, ge=1)
    rate_limit_media_upload_window_seconds: int = Field(default=300, ge=1)
    rate_limit_verification_submit_max: int = Field(default=5, ge=1)
    rate_limit_verification_submit_window_seconds: int = Field(default=300, ge=1)
    rate_limit_public_discovery_max: int = Field(default=60, ge=1)
    rate_limit_public_discovery_window_seconds: int = Field(default=60, ge=1)
    rate_limit_pricing_estimate_max: int = Field(default=40, ge=1)
    rate_limit_pricing_estimate_window_seconds: int = Field(default=60, ge=1)
    rate_limit_quotation_create_max: int = Field(default=15, ge=1)
    rate_limit_quotation_create_window_seconds: int = Field(default=300, ge=1)
    rate_limit_chat_send_max: int = Field(default=30, ge=1)
    rate_limit_chat_send_window_seconds: int = Field(default=60, ge=1)
    rate_limit_order_upload_max: int = Field(default=15, ge=1)
    rate_limit_order_upload_window_seconds: int = Field(default=300, ge=1)
    rate_limit_payment_submit_max: int = Field(default=10, ge=1)
    rate_limit_payment_submit_window_seconds: int = Field(default=300, ge=1)
    rate_limit_nearby_search_max: int = Field(default=60, ge=1)
    rate_limit_nearby_search_window_seconds: int = Field(default=60, ge=1)

    # Phase 8 (Revised) Manual Payments & Indore-Only Service Operations
    payment_require_before_work: bool = Field(
        default=True,
        description="Require admin-approved order.payment_status == SUCCEEDED before work starts",
    )
    max_payment_proof_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)
    default_service_city: str = Field(default="Indore")
    nearby_radii_km: str = Field(default="5,10,15")

    # Media Storage (local dev backend; AWS S3 in production)
    storage_backend: Literal["local", "s3"] = Field(default="local")
    storage_local_root: str = Field(default="./storage_uploads")
    aws_s3_presigned_url_expire_seconds: int = Field(default=300, ge=30, le=3600)
    max_profile_photo_bytes: int = Field(default=5 * 1024 * 1024, ge=1024)
    max_document_file_bytes: int = Field(default=15 * 1024 * 1024, ge=1024)
    max_order_attachment_bytes: int = Field(default=20 * 1024 * 1024, ge=1024)

    # Phase 11 Distributed Rate Limiting (memory for dev/test; redis for multi-task prod)
    rate_limit_backend: Literal["memory", "redis"] = Field(default="memory")
    redis_url: str | None = Field(default=None)
    redis_key_prefix: str = Field(default="acadly:rl")
    rate_limit_fail_closed: bool = Field(
        default=True,
        description="Return 503 if Redis is unreachable instead of falling back to local memory",
    )

    # Phase 7/11 Chat & Malware Scanning
    chat_max_message_length: int = Field(default=4000, ge=50, le=20000)
    malware_scan_enabled: bool = Field(
        default=False,
        description="Enable external malware scanning (e.g. ClamAV) before marking files CLEAN",
    )
    malware_scan_host: str | None = Field(default=None)
    malware_scan_port: int = Field(default=3310, ge=1, le=65535)
    malware_scan_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    file_allow_unscanned_downloads: bool = Field(
        default=False,
        description=(
            "Explicit opt-in to download PENDING_SCAN files when no scanner is configured "
            "(never enable in production)"
        ),
    )

    # Google OAuth 2.0 (never hardcode real credentials)
    google_client_id: str | None = Field(default=None)
    google_client_secret: str | None = Field(default=None)
    google_redirect_uri: str | None = Field(default=None)

    # Email Provider (console for dev/test; smtp for production)
    email_provider: EmailProvider = Field(default="console")
    email_from_address: str = Field(default="no-reply@acadly.local")
    smtp_host: str | None = Field(default=None)
    smtp_port: int = Field(default=587)
    smtp_username: str | None = Field(default=None)
    smtp_password: str | None = Field(default=None)
    smtp_use_tls: bool = Field(default=True)

    # AWS placeholders (configured in deployment environments)
    aws_region: str = Field(default="us-east-1")
    aws_s3_bucket: str | None = Field(default=None)
    aws_kms_key_id: str | None = Field(default=None)
    aws_secrets_manager_secret_name: str | None = Field(default=None)
    cloudwatch_log_group: str = Field(default="/acadly/backend/dev")

    @field_validator("database_url", "alembic_database_url")
    @classmethod
    def validate_database_urls(cls, value: str | None) -> str | None:
        return normalize_database_url(value)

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
    def resolved_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_env in {"production", "staging"}

    @property
    def google_oauth_configured(self) -> bool:
        return bool(
            self.google_client_id and self.google_client_secret and self.google_redirect_uri
        )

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
