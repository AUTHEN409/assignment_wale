"""Security middleware and HTTP security header helpers."""

import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import request_id_ctx
from app.core.metrics import metrics_collector

logger = logging.getLogger("app.http")

_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestContextAndSecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach request ID, structured request log, and defensive security headers."""

    def __init__(self, app, *, is_production: bool = False) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.is_production = is_production

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming_id = request.headers.get("X-Request-ID")
        if incoming_id and _SAFE_REQUEST_ID_RE.match(incoming_id.strip()):
            request_id = incoming_id.strip()
        else:
            request_id = str(uuid.uuid4())
        token = request_id_ctx.set(request_id)
        start = time.perf_counter()

        try:
            response = await call_next(request)
            duration_ms = round((time.perf_counter() - start) * 1000, 2)

            response.headers["X-Request-ID"] = request_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
            response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
            response.headers["Cross-Origin-Resource-Policy"] = "same-site"
            if request.url.path.startswith("/api/"):
                response.headers["Content-Security-Policy"] = (
                    "default-src 'none'; frame-ancestors 'none'"
                )

            if self.is_production:
                response.headers["Strict-Transport-Security"] = (
                    "max-age=63072000; includeSubDomains; preload"
                )

            try:
                route_obj = request.scope.get("route")
                route_tpl = getattr(route_obj, "path", None) or "unmatched"
                metrics_collector.record_http_request(
                    route_template=str(route_tpl),
                    status_code=response.status_code,
                    duration_ms=duration_ms,
                )
            except Exception:  # noqa: BLE001
                logger.debug("metrics_record_failed", extra={"event": "metrics_record_failed"})

            logger.info(
                "http_request",
                extra={
                    "event": "http_request",
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            return response
        finally:
            request_id_ctx.reset(token)
