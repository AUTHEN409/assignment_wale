"""Live Redis integration tests for Phase 15 Task 2.

Honestly skipped when TEST_REDIS_URL is not configured in the environment.
Never substitutes mocked Redis clients for real Redis validation.
"""

from __future__ import annotations

import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException

from app.core.rate_limit import RedisSlidingWindowRateLimiter

REDIS_URL = os.getenv("TEST_REDIS_URL", "").strip()

pytestmark = pytest.mark.skipif(
    not REDIS_URL.startswith(("redis://", "rediss://")),
    reason="BLOCKED: TEST_REDIS_URL not set; live Redis required for this suite.",
)


def _new_limiter(fail_closed: bool = True) -> RedisSlidingWindowRateLimiter:
    prefix = f"acadly:test:{uuid.uuid4().hex[:10]}"
    return RedisSlidingWindowRateLimiter(
        redis_url=REDIS_URL,
        key_prefix=prefix,
        fail_closed=fail_closed,
    )


def test_redis_live_ping_and_rate_limit_429() -> None:
    rl = _new_limiter()
    try:
        assert rl.ping() is True
        rl.check("endpoint:user:1", limit=2, window_seconds=30)
        rl.check("endpoint:user:1", limit=2, window_seconds=30)
        with pytest.raises(HTTPException) as exc:
            rl.check("endpoint:user:1", limit=2, window_seconds=30)
        assert exc.value.status_code == 429
    finally:
        rl.reset()
        rl.close()


def test_redis_live_user_and_ip_isolation() -> None:
    rl = _new_limiter()
    try:
        rl.check("login:user:a", limit=1, window_seconds=30)
        # Separate user & IP keys must remain independent
        rl.check("login:user:b", limit=1, window_seconds=30)
        rl.check("login:ip:10.0.0.1", limit=1, window_seconds=30)
        with pytest.raises(HTTPException) as exc:
            rl.check("login:user:a", limit=1, window_seconds=30)
        assert exc.value.status_code == 429
    finally:
        rl.reset()
        rl.close()


def test_redis_live_ttl_expiration() -> None:
    rl = _new_limiter()
    try:
        rl.check("ttl:key", limit=1, window_seconds=1)
        with pytest.raises(HTTPException):
            rl.check("ttl:key", limit=1, window_seconds=1)
        time.sleep(1.25)
        rl.check("ttl:key", limit=1, window_seconds=1)
    finally:
        rl.reset()
        rl.close()


def test_redis_live_concurrent_requests_enforce_exact_limit() -> None:
    rl = _new_limiter()
    try:
        def _hit(_: int) -> bool:
            try:
                rl.check("conc:key", limit=5, window_seconds=30)
                return True
            except HTTPException as exc:
                assert exc.status_code == 429
                return False

        with ThreadPoolExecutor(max_workers=12) as ex:
            allowed = sum(1 for ok in ex.map(_hit, range(20)) if ok)
        assert allowed == 5
    finally:
        rl.reset()
        rl.close()


def test_redis_live_unreachable_fails_closed_503() -> None:
    rl = RedisSlidingWindowRateLimiter(
        redis_url="redis://127.0.0.1:1/0",
        key_prefix=f"acadly:bad:{uuid.uuid4().hex[:8]}",
        fail_closed=True,
        socket_timeout_seconds=1.0,
    )
    try:
        assert rl.ping() is False
        with pytest.raises(HTTPException) as exc:
            rl.check("any:key", limit=5, window_seconds=30)
        assert exc.value.status_code == 503
    finally:
        rl.close()
