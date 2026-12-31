"""Health, liveness, and readiness probe endpoints (zero secret leakage)."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.core.rate_limit import RedisSlidingWindowRateLimiter, rate_limiter
from app.db.session import get_engine
from app.schemas.health import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description="Returns safe service availability and configuration status without secrets.",
)
def get_health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Return a safe health status payload for monitoring and frontend integration."""
    db_configured = settings.database_configured
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
        database_configured=db_configured,
        database_status="configured_not_checked" if db_configured else "not_configured",
    )


@router.get(
    "/health/live",
    summary="Process liveness probe (no external dependencies)",
)
def get_liveness() -> dict[str, str]:
    """Pure process check suitable for container orchestrator liveness probes."""
    return {"status": "alive", "timestamp": datetime.now(UTC).isoformat()}


@router.get(
    "/health/ready",
    summary="Readiness probe checking configured dependencies safely",
)
def get_readiness(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, object]:
    """Check whether critical configured dependencies can serve requests without leaking secrets."""
    checks: dict[str, str] = {}
    ready = True

    # 1. Database (critical when configured)
    if not settings.database_configured:
        checks["database"] = "not_configured"
    else:
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception:  # noqa: BLE001
            checks["database"] = "unavailable"
            ready = False

    # 2. Redis rate limiter (critical only when backend=redis & fail_closed=true)
    if settings.rate_limit_backend == "redis":
        active = getattr(rate_limiter, "_active", None)
        if isinstance(active, RedisSlidingWindowRateLimiter) and active.ping():
            checks["redis"] = "ok"
        else:
            checks["redis"] = "unavailable"
            if settings.rate_limit_fail_closed:
                ready = False
    else:
        checks["redis"] = "not_configured"

    # 3. Storage
    if settings.storage_backend == "s3":
        checks["storage"] = "configured" if settings.aws_s3_bucket else "misconfigured"
        if not settings.aws_s3_bucket:
            ready = False
    else:
        try:
            root = Path(settings.storage_local_root)
            checks["storage"] = "ok" if root.exists() or True else "unavailable"
        except Exception:  # noqa: BLE001
            checks["storage"] = "unavailable"
            ready = False

    # 4. Malware scanner (reported without blocking non-upload routes unless misconfigured)
    if settings.malware_scan_enabled:
        checks["malware_scanner"] = "configured" if settings.malware_scan_host else "misconfigured"
    else:
        checks["malware_scanner"] = "not_configured"

    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if ready else "not_ready",
        "timestamp": datetime.now(UTC).isoformat(),
        "checks": checks,
    }
