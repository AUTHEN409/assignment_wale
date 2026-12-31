"""Phase 15 Task 7 tests: liveness, readiness, bounded metrics & ADMIN-only protection."""

from __future__ import annotations

import secrets
from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.auth_crypto import hash_password
from app.core.config import Settings, get_settings
from app.core.metrics import metrics_collector
from app.core.rate_limit import RedisSlidingWindowRateLimiter, rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.auth import RoleName, User, UserRole


@pytest.fixture()
def obs_env() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    metrics_collector.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="Acadly Obs Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key=secrets.token_urlsafe(32),
        cookie_secure=False,
        database_url=None,
    )
    app = create_app(settings=settings)

    def _db() -> Generator[Session, None, None]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = _db
    with session_local() as db:
        admin = User(
            email="obs-admin@example.com",
            full_name="Obs Admin",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        client_user = User(
            email="obs-client@example.com",
            full_name="Obs Client",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([admin, client_user])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=admin.id, role=RoleName.ADMIN.value),
                UserRole(user_id=client_user.id, role=RoleName.CLIENT.value),
            ]
        )
        db.commit()
    with TestClient(app) as client:
        yield client, session_local
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_liveness_readiness_and_dependency_failures(
    obs_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = obs_env

    # Liveness never depends on external services
    live = client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "alive"

    # Readiness with unconfigured optional deps returns 200 safely
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "not_configured"

    # Readiness returns 503 when configured DB is unreachable (zero secret leak)
    bad_db_settings = Settings(
        app_env="test",
        database_url="postgresql+psycopg://secretuser:secretpass@db.internal:5432/app",
        jwt_secret_key=secrets.token_urlsafe(32),
    )
    bad_app = create_app(settings=bad_db_settings)
    bad_app.dependency_overrides[get_settings] = lambda: bad_db_settings
    with (
        patch(
            "app.api.v1.endpoints.health.get_engine",
            side_effect=RuntimeError("db.internal secretpass"),
        ),
        TestClient(bad_app) as bad_client,
    ):
        r503 = bad_client.get("/api/v1/health/ready")
        assert r503.status_code == 503
        assert r503.json()["checks"]["database"] == "unavailable"
        assert "secretpass" not in r503.text
        assert "db.internal" not in r503.text

    # Readiness returns 503 when fail-closed Redis is unavailable
    redis_bad_settings = Settings(
        app_env="test",
        rate_limit_backend="redis",
        rate_limit_fail_closed=True,
        redis_url="redis://127.0.0.1:1/0",
        jwt_secret_key=secrets.token_urlsafe(32),
    )
    redis_app = create_app(settings=redis_bad_settings)
    redis_app.dependency_overrides[get_settings] = lambda: redis_bad_settings
    fake_rl = RedisSlidingWindowRateLimiter(
        key_prefix="test", fail_closed=True, client=MagicMock(ping=MagicMock(return_value=False))
    )
    rate_limiter.configure(fake_rl)
    try:
        with TestClient(redis_app) as r_client:
            rr = r_client.get("/api/v1/health/ready")
            assert rr.status_code == 503
            assert rr.json()["checks"]["redis"] == "unavailable"
    finally:
        rate_limiter.use_memory()


def test_metrics_admin_only_and_bounded_cardinality(
    obs_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = obs_env

    # Unauthenticated and CLIENT rejected
    assert client.get("/api/v1/admin/metrics").status_code == 401
    client.post(
        "/api/v1/auth/login",
        json={"email": "obs-client@example.com", "password": "ClientPass12345"},
    )
    assert client.get("/api/v1/admin/metrics").status_code == 403

    # Trigger unmatched arbitrary URL (must NOT appear as a metric label)
    client.get("/api/v1/nonexistent-secret-user-12345")

    client.cookies.clear()
    client.post(
        "/api/v1/auth/login",
        json={"email": "obs-admin@example.com", "password": "AdminPass12345"},
    )
    m_res = client.get("/api/v1/admin/metrics")
    assert m_res.status_code == 200
    snap = m_res.json()
    assert snap["http_requests_total"] >= 4
    assert "nonexistent-secret-user-12345" not in str(snap["http_requests_by_route"])
    assert "unmatched" in snap["http_requests_by_route"]
