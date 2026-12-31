"""Phase 15 Task 5 security audit regression tests."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_request_id_sanitization_and_api_security_headers() -> None:
    app = create_app(
        settings=Settings(
            app_env="test",
            log_level="WARNING",
            jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        )
    )
    with TestClient(app) as client:
        # Malicious X-Request-ID with spaces/symbols is replaced with a fresh UUID
        bad_id = "bad id; <script>alert(1)</script>"
        res = client.get("/api/v1/health", headers={"X-Request-ID": bad_id})
        assert res.status_code == 200
        returned_id = res.headers["X-Request-ID"]
        assert returned_id != bad_id
        uuid.UUID(returned_id)

        # Defense-in-depth headers present on API responses
        assert (
            res.headers["Content-Security-Policy"]
            == "default-src 'none'; frame-ancestors 'none'"
        )
        assert res.headers["Cross-Origin-Opener-Policy"] == "same-origin"
        assert res.headers["Cross-Origin-Resource-Policy"] == "same-site"
        assert res.headers["X-Content-Type-Options"] == "nosniff"
        assert res.headers["X-Frame-Options"] == "DENY"

        # Valid safe X-Request-ID is preserved
        good = client.get("/api/v1/health", headers={"X-Request-ID": "req-abc_123.45"})
        assert good.headers["X-Request-ID"] == "req-abc_123.45"


def test_production_startup_fails_safely_on_insecure_settings() -> None:
    with pytest.raises(ValueError, match="APP_DEBUG"):
        create_app(
            settings=Settings(
                app_env="production",
                app_debug=True,
                jwt_secret_key="x" * 40,
                database_url="postgresql+psycopg://u:p@db/app",
                cors_allowed_origins="https://app.example.com",
            )
        )

    with pytest.raises(ValueError, match="FILE_ALLOW_UNSCANNED_DOWNLOADS"):
        create_app(
            settings=Settings(
                app_env="production",
                app_debug=False,
                file_allow_unscanned_downloads=True,
                jwt_secret_key="x" * 40,
                database_url="postgresql+psycopg://u:p@db/app",
                cors_allowed_origins="https://app.example.com",
            )
        )

    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        create_app(
            settings=Settings(
                app_env="production",
                app_debug=False,
                jwt_secret_key="short",
                database_url="postgresql+psycopg://u:p@db/app",
                cors_allowed_origins="https://app.example.com",
            )
        )

    with pytest.raises(ValueError, match="DATABASE_URL"):
        create_app(
            settings=Settings(
                app_env="production",
                app_debug=False,
                jwt_secret_key="x" * 40,
                database_url=None,
                cors_allowed_origins="https://app.example.com",
            )
        )

    with pytest.raises(ValueError, match="Wildcard CORS origin"):
        create_app(
            settings=Settings(
                app_env="production",
                app_debug=False,
                jwt_secret_key="x" * 40,
                database_url="postgresql+psycopg://u:p@db/app",
                cors_allowed_origins="*",
            )
        )
