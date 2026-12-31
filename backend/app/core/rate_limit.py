"""Distributed & process-local sliding-window rate limiting.

- Local dev/test: SlidingWindowRateLimiter (in-memory, thread-safe).
- Production multi-instance: RedisSlidingWindowRateLimiter backed by Redis sorted sets.
- Safe failure handling: fail-closed (HTTP 503) by default when Redis is unreachable, or
  explicitly logged fail-open fallback to local memory when RATE_LIMIT_FAIL_CLOSED=false.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Protocol

from fastapi import HTTPException, status

logger = logging.getLogger("app.rate_limit")


class RateLimiterBackend(Protocol):
    def check(self, key: str, *, limit: int, window_seconds: int) -> None: ...

    def reset(self) -> None: ...

    def close(self) -> None: ...


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter (single process)."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait before trying again.",
                    headers={"Retry-After": str(window_seconds)},
                )
            bucket.append(now)

    def reset(self) -> None:
        """Clear all rate-limit buckets (used by automated tests)."""
        with self._lock:
            self._buckets.clear()

    def close(self) -> None:
        """No-op for in-memory rate limiter."""


class RedisSlidingWindowRateLimiter:
    """Distributed sliding-window rate limiter backed by Redis sorted sets."""

    def __init__(
        self,
        *,
        redis_url: str | None = None,
        key_prefix: str = "acadly:rl",
        fail_closed: bool = True,
        socket_timeout_seconds: float = 2.0,
        fallback: SlidingWindowRateLimiter | None = None,
        client: object | None = None,
    ) -> None:
        self.redis_url = redis_url
        self.key_prefix = key_prefix.strip(":") or "acadly:rl"
        self.fail_closed = fail_closed
        self.socket_timeout_seconds = socket_timeout_seconds
        self._fallback = fallback or SlidingWindowRateLimiter()
        self._client = client
        self._client_lock = threading.Lock()

    def _get_client(self):  # type: ignore[no-untyped-def]
        if self._client is not None:
            return self._client
        with self._client_lock:
            if self._client is not None:
                return self._client
            if not self.redis_url:
                raise RuntimeError(
                    "REDIS_URL must be configured when RATE_LIMIT_BACKEND=redis."
                )
            import redis

            self._client = redis.Redis.from_url(
                self.redis_url,
                socket_timeout=self.socket_timeout_seconds,
                socket_connect_timeout=self.socket_timeout_seconds,
                retry_on_timeout=False,
                socket_keepalive=True,
                health_check_interval=30,
                decode_responses=True,
            )
            return self._client

    def ping(self) -> bool:
        """Return True if Redis responds to PING within bounded timeout."""
        try:
            return bool(self._get_client().ping())
        except Exception:  # noqa: BLE001
            logger.error("redis_ping_failed", extra={"event": "redis_ping_failed"})
            return False

    def close(self) -> None:
        """Safely release underlying Redis connection pool resources."""
        with self._client_lock:
            client = self._client
            self._client = None
        if client is None:
            return
        closer = getattr(client, "close", None)
        if callable(closer):
            try:
                closer()
            except Exception:  # noqa: BLE001
                logger.debug("redis_close_failed", extra={"event": "redis_rl_close"})

    def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        now_ms = int(time.time() * 1000)
        cutoff_ms = now_ms - (window_seconds * 1000)
        redis_key = f"{self.key_prefix}:{key}"
        member = f"{now_ms}:{uuid.uuid4().hex}"
        try:
            client = self._get_client()
            pipe = client.pipeline(transaction=True)
            pipe.zremrangebyscore(redis_key, "-inf", cutoff_ms)
            pipe.zcard(redis_key)
            pipe.zadd(redis_key, {member: now_ms})
            pipe.expire(redis_key, window_seconds + 1)
            results = pipe.execute()
            current_count = int(results[1])
        except Exception as exc:  # noqa: BLE001
            logger.error("redis_rate_limiter_error", extra={"event": "redis_rl_error"})
            if self.fail_closed:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Rate limiting service temporarily unavailable.",
                ) from exc
            self._fallback.check(key, limit=limit, window_seconds=window_seconds)
            return

        if current_count >= limit:
            # Remove the optimistically added member so rejected hits do not extend lockouts.
            try:
                self._get_client().zrem(redis_key, member)
            except Exception:  # noqa: BLE001
                logger.debug("redis_zrem_cleanup_failed", extra={"event": "redis_rl_cleanup"})
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait before trying again.",
                headers={"Retry-After": str(window_seconds)},
            )

    def reset(self) -> None:
        """Clear local fallback and Redis keys matching prefix (tests only)."""
        self._fallback.reset()
        try:
            client = self._get_client()
            keys = list(client.scan_iter(match=f"{self.key_prefix}:*"))
            if keys:
                client.delete(*keys)
        except Exception:  # noqa: BLE001
            logger.debug("redis_reset_failed", extra={"event": "redis_rl_reset"})


class _RateLimiterProxy:
    """Global proxy preserving existing `rate_limiter.check(...)` imports across the app."""

    def __init__(self) -> None:
        self._local = SlidingWindowRateLimiter()
        self._active: RateLimiterBackend = self._local

    def configure(self, backend: RateLimiterBackend) -> None:
        self._active = backend

    def use_memory(self) -> None:
        self._active = self._local

    def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        self._active.check(key, limit=limit, window_seconds=window_seconds)

    def reset(self) -> None:
        self._active.reset()

    def close(self) -> None:
        self._active.close()


def configure_rate_limiter_from_settings(settings: object) -> RateLimiterBackend:
    """Configure global rate limiter from app Settings without breaking local tests."""
    backend_name = getattr(settings, "rate_limit_backend", "memory")
    if backend_name == "redis":
        redis_limiter = RedisSlidingWindowRateLimiter(
            redis_url=getattr(settings, "redis_url", None),
            key_prefix=getattr(settings, "redis_key_prefix", "acadly:rl"),
            fail_closed=bool(getattr(settings, "rate_limit_fail_closed", True)),
        )
        rate_limiter.configure(redis_limiter)
        return redis_limiter
    rate_limiter.use_memory()
    return rate_limiter


rate_limiter = _RateLimiterProxy()
