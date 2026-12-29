"""Health endpoint unit tests."""

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


def test_health_endpoint_returns_safe_payload(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "Acadly API Test"
    assert body["version"] == "0.1.0-test"
    assert body["environment"] == "test"
    assert body["database_configured"] is False
    assert body["database_status"] == "not_configured"
    assert "timestamp" in body

    # Ensure no sensitive keys leak into the payload
    forbidden_keys = {"database_url", "secret", "password", "token", "aws_kms_key_id"}
    assert forbidden_keys.isdisjoint(set(body.keys()))


def test_health_endpoint_does_not_expose_database_url() -> None:
    secret_url = "postgresql+psycopg://user:supersecret@db.internal:5432/acadly"
    settings = Settings(app_env="test", database_url=secret_url)
    app = create_app(settings=settings)
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    raw = response.text
    assert "supersecret" not in raw
    assert "db.internal" not in raw
    body = response.json()
    assert body["database_configured"] is True
    assert body["database_status"] == "configured_not_checked"
