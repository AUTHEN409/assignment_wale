"""Shared pytest fixtures for the backend API foundation."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture()
def test_settings() -> Settings:
    """Isolated settings for deterministic unit tests."""
    return Settings(
        app_name="Acadly API Test",
        app_env="test",
        app_debug=False,
        app_version="0.1.0-test",
        api_v1_prefix="/api/v1",
        log_level="WARNING",
        cors_allowed_origins="http://localhost:3000",
        database_url=None,
    )


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    """Create a FastAPI TestClient wired with test settings."""
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()
