import pytest

from app.config.settings import AppSettings
from app.core.production import validate_production_settings


def production_settings(**overrides) -> AppSettings:
    values = {
        "environment": "production",
        "database_url": "postgresql+asyncpg://user:pass@db/app",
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
        "trusted_hosts": ["app.example.com"],
        "smtp_starttls": True,
        "smtp_ssl": False,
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
        ("trusted_hosts", [], "TRUSTED_HOSTS"),
        ("trusted_hosts", ["*"], "TRUSTED_HOSTS"),
        (
            "database_url",
            "sqlite+aiosqlite:///./app.db",
            "DATABASE_URL",
        ),
        (
            "session_cookie_name",
            "__Host-aiu_csrf",
            "cookie names",
        ),
        ("smtp_starttls", False, "SMTP_SSL or SMTP_STARTTLS"),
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


def test_default_bootstrap_password_is_rejected(monkeypatch):
    monkeypatch.setenv(
        "BOOTSTRAP_ADMIN_PASSWORD",
        "ChangeThisAdminPassword123",
    )

    with pytest.raises(RuntimeError, match="BOOTSTRAP_ADMIN_PASSWORD"):
        validate_production_settings(production_settings())


@pytest.mark.parametrize(
    "environment",
    ["production", "staging", " Production ", "STAGING"],
)
def test_production_like_environment_names_are_normalized(environment):
    config = AppSettings(environment=environment)

    assert config.environment in {"production", "staging"}


@pytest.mark.parametrize("environment", ["prod", "live", ""])
def test_unknown_environment_names_are_rejected(environment):
    with pytest.raises(ValueError):
        AppSettings(environment=environment)
