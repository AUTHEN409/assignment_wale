"""Security headers, CORS allowlist, and safe error envelope tests."""

from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_security_headers_present_on_responses(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.headers.get("X-Request-ID")
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert response.headers.get("Permissions-Policy")


def test_cors_allows_configured_origin_and_blocks_unknown(client: TestClient) -> None:
    allowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"

    blocked = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://evil.example.org",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None


def test_not_found_returns_safe_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error_code"] == "HTTP_404"
    assert "request_id" in body
    assert "traceback" not in response.text.lower()


def test_unhandled_exception_does_not_leak_internal_details() -> None:
    settings = Settings(app_env="test")
    app = create_app(settings=settings)

    boom_router = APIRouter()

    @boom_router.get("/boom")
    def trigger_boom() -> None:
        raise RuntimeError("sensitive internal connection failure token=abc123")

    app.include_router(boom_router, prefix="/api/v1")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/v1/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["error_code"] == "INTERNAL_SERVER_ERROR"
    assert "abc123" not in response.text
    assert "RuntimeError" not in response.text
