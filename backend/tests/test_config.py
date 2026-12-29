"""Configuration validation tests."""

import pytest

from app.core.config import Settings


def test_cors_origins_parses_comma_separated_values() -> None:
    settings = Settings(
        app_env="development",
        cors_allowed_origins="http://localhost:3000, https://app.example.com/ ",
    )
    assert settings.cors_origins_list == ["http://localhost:3000", "https://app.example.com"]


def test_production_rejects_wildcard_cors_origin() -> None:
    settings = Settings(app_env="production", cors_allowed_origins="*")
    with pytest.raises(ValueError, match="Wildcard CORS origin"):
        _ = settings.cors_origins_list


def test_invalid_log_level_raises_validation_error() -> None:
    with pytest.raises(ValueError, match="LOG_LEVEL"):
        Settings(log_level="VERBOSE")


def test_production_disables_openapi_docs() -> None:
    settings = Settings(app_env="production")
    assert settings.docs_url is None
    assert settings.redoc_url is None
    assert settings.openapi_url is None
