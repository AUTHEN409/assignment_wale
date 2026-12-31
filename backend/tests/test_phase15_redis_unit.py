"""Unit & mocked Redis tests for Phase 15 Task 2 (no live Redis required)."""

from __future__ import annotations

import logging
import sys
import types
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.core.rate_limit import RedisSlidingWindowRateLimiter


def test_redis_client_init_uses_bounded_timeouts_and_health_check() -> None:
    fake_client = MagicMock()
    mock_from_url = MagicMock(return_value=fake_client)
    fake_redis_mod = types.ModuleType("redis")
    fake_redis_cls = types.SimpleNamespace(from_url=mock_from_url)
    fake_redis_mod.Redis = fake_redis_cls  # type: ignore[attr-defined]
    with patch.dict(sys.modules, {"redis": fake_redis_mod}):
        rl = RedisSlidingWindowRateLimiter(
            redis_url="rediss://user:secret@redis.internal:6380/0",
            key_prefix="acadly:test",
            socket_timeout_seconds=1.5,
        )
        assert rl.ping() is True
        mock_from_url.assert_called_once_with(
            "rediss://user:secret@redis.internal:6380/0",
            socket_timeout=1.5,
            socket_connect_timeout=1.5,
            retry_on_timeout=False,
            socket_keepalive=True,
            health_check_interval=30,
            decode_responses=True,
        )
        rl.close()
        fake_client.close.assert_called_once()


def test_redis_outage_fail_closed_and_recovery_without_secret_leak(
    caplog: pytest.LogCaptureFixture,
) -> None:
    failing_client = MagicMock()
    pipe = MagicMock()
    pipe.execute.side_effect = [TimeoutError("redis timeout"), [0, 0, 1, True]]
    failing_client.pipeline.return_value = pipe

    rl = RedisSlidingWindowRateLimiter(
        redis_url="rediss://user:supersecret@redis.internal:6380/0",
        key_prefix="acadly:rec",
        fail_closed=True,
        client=failing_client,
    )
    with caplog.at_level(logging.ERROR, logger="app.rate_limit"), pytest.raises(
        HTTPException
    ) as exc:
        rl.check("login:ip:1.2.3.4", limit=5, window_seconds=60)
    assert exc.value.status_code == 503
    assert "supersecret" not in caplog.text

    # Subsequent call recovers cleanly once Redis responds again
    rl.check("login:ip:1.2.3.4", limit=5, window_seconds=60)
    rl.close()


def test_redis_fail_open_falls_back_to_local_memory() -> None:
    broken = MagicMock()
    pipe = MagicMock()
    pipe.execute.side_effect = ConnectionError("down")
    broken.pipeline.return_value = pipe

    rl = RedisSlidingWindowRateLimiter(
        key_prefix="acadly:fo",
        fail_closed=False,
        client=broken,
    )
    rl.check("user:42", limit=1, window_seconds=60)
    with pytest.raises(HTTPException) as exc:
        rl.check("user:42", limit=1, window_seconds=60)
    assert exc.value.status_code == 429


def test_redis_ping_false_on_error_and_concurrent_init_single_client() -> None:
    fake_client = MagicMock()
    fake_client.ping.side_effect = ConnectionError("refused")
    rl_bad = RedisSlidingWindowRateLimiter(key_prefix="acadly:p", client=fake_client)
    assert rl_bad.ping() is False

    created_client = MagicMock()
    mock_from_url = MagicMock(return_value=created_client)
    fake_redis_mod = types.ModuleType("redis")
    fake_redis_mod.Redis = types.SimpleNamespace(from_url=mock_from_url)  # type: ignore[attr-defined]
    with patch.dict(sys.modules, {"redis": fake_redis_mod}):
        rl_conc = RedisSlidingWindowRateLimiter(
            redis_url="redis://localhost:6379/0",
            key_prefix="acadly:init",
        )
        with ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(lambda _: rl_conc._get_client(), range(8)))
        assert all(r is created_client for r in results)
        mock_from_url.assert_called_once()
