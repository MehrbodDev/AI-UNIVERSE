import pytest

from app.config.settings import AppSettings
from app.core.production import validate_production_settings


def production_settings(**overrides) -> AppSettings:
    values = {
        "environment": "production",
        "session_cookie_secure": True,
        "auto_create_schema": False,
        "expose_dev_tokens": False,
        "allow_public_registration": False,
        "enable_legacy_api": False,
        "session_cookie_name": "__Host-aiu_session",
        "csrf_cookie_name": "__Host-aiu_csrf",
        "email_backend": "smtp",
        "smtp_host": "smtp.example.com",
        "redis_url": "redis://redis:6379/0",
        "app_base_url": "https://app.example.com",
        "debug": False,
        "cors_origins": ["https://app.example.com"],
    }
    values.update(overrides)

    return AppSettings(**values)


def test_valid_production_configuration_passes():
    validate_production_settings(production_settings())


def test_development_configuration_is_not_restricted():
    validate_production_settings(
        AppSettings(environment="development")
    )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("session_cookie_secure", False, "SESSION_COOKIE_SECURE"),
        ("session_cookie_name", "aiu_session", "__Host-"),
        ("auto_create_schema", True, "AUTO_CREATE_SCHEMA"),
        ("expose_dev_tokens", True, "EXPOSE_DEV_TOKENS"),
        (
            "allow_public_registration",
            True,
            "ALLOW_PUBLIC_REGISTRATION",
        ),
        ("redis_url", None, "REDIS_URL"),
        ("enable_legacy_api", True, "ENABLE_LEGACY_API"),
        ("email_backend", "disabled", "EMAIL_BACKEND"),
        ("app_base_url", "http://localhost:3000", "HTTPS"),
        ("debug", True, "APP_DEBUG"),
        (
            "cors_origins",
            ["http://app.example.com"],
            "CORS_ORIGINS",
        ),
    ],
)
def test_insecure_production_configuration_fails(
    field,
    value,
    message,
):
    with pytest.raises(RuntimeError, match=message):
        validate_production_settings(
            production_settings(**{field: value})
        )
