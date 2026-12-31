"""FastAPI application entry point and factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.rate_limit import configure_rate_limiter_from_settings, rate_limiter
from app.core.security import RequestContextAndSecurityHeadersMiddleware

logger = logging.getLogger("app.startup")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Emit structured startup and shutdown lifecycle events."""
    settings = get_settings()
    logger.info(
        "service_starting",
        extra={"event": "service_starting"},
    )
    logger.info(
        "Environment=%s Version=%s DatabaseConfigured=%s",
        settings.app_env,
        settings.app_version,
        settings.database_configured,
    )
    yield
    rate_limiter.close()
    logger.info(
        "service_stopping",
        extra={"event": "service_stopping"},
    )


def _validate_production_settings(settings: Settings) -> None:
    """Fail fast on unsafe production configuration before serving requests."""
    if not settings.is_production:
        return
    if settings.app_debug:
        raise ValueError("APP_DEBUG must be false in production.")
    if settings.file_allow_unscanned_downloads:
        raise ValueError("FILE_ALLOW_UNSCANNED_DOWNLOADS must be false in production.")
    if not settings.jwt_secret_key or len(settings.jwt_secret_key.strip()) < 32:
        raise ValueError("JWT_SECRET_KEY (>= 32 chars) must be set in production.")
    if not settings.database_configured:
        raise ValueError("DATABASE_URL must be configured in production.")
    # Triggers wildcard CORS check in Settings.cors_origins_list
    _ = settings.cors_origins_list


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    resolved_settings = settings or get_settings()
    _validate_production_settings(resolved_settings)
    configure_logging(resolved_settings.log_level)
    configure_rate_limiter_from_settings(resolved_settings)

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "Assignment Wale API — Indore-focused academic services marketplace featuring "
            "authentication, RBAC, profiles, discovery, quotations, orders, secure chat, "
            "manual payments, double-entry accounting, payouts, refunds, and notifications."
        ),
        debug=resolved_settings.app_debug,
        docs_url=resolved_settings.docs_url,
        redoc_url=resolved_settings.redoc_url,
        openapi_url=resolved_settings.openapi_url,
        lifespan=lifespan,
    )

    # Strict CORS allowlist (never wildcard with credentials).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-CSRF-Token"],
    )

    # Request ID correlation, structured access logging, and defensive security headers.
    app.add_middleware(
        RequestContextAndSecurityHeadersMiddleware,
        is_production=resolved_settings.is_production,
    )

    register_exception_handlers(app)

    # Versioned API routes
    app.include_router(api_v1_router, prefix=resolved_settings.api_v1_prefix)

    return app


app = create_app()
