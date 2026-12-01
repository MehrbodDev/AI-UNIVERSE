"""Fail-closed validation for production configuration."""

from __future__ import annotations

from urllib.parse import urlsplit

from app.config.settings import AppSettings, settings


def validate_production_settings(
    config: AppSettings | None = None,
) -> None:
    """Reject insecure production configurations before startup."""

    current = config or settings

    if current.environment != "production":
        return

    problems: list[str] = []

    if not current.session_cookie_secure:
        problems.append("SESSION_COOKIE_SECURE must be true")

    for cookie_name in (
        current.session_cookie_name,
        current.csrf_cookie_name,
    ):
        if not cookie_name.startswith("__Host-"):
            problems.append(
                "Production session and CSRF cookies must use the __Host- prefix"
            )
            break

    if current.auto_create_schema:
        problems.append(
            "AUTO_CREATE_SCHEMA must be false; use Alembic migrations"
        )

    if current.expose_dev_tokens:
        problems.append("EXPOSE_DEV_TOKENS must be false")

    if current.allow_public_registration:
        problems.append(
            "ALLOW_PUBLIC_REGISTRATION must be false until email delivery "
            "and approved age assurance are configured"
        )

    if current.enable_legacy_api:
        problems.append(
            "ENABLE_LEGACY_API must be false in production; unauthenticated "
            "legacy chat endpoints bypass authentication and quotas"
        )

    if current.email_backend != "smtp":
        problems.append(
            "EMAIL_BACKEND must be smtp in production for verification, "
            "password reset, and invitations"
        )

    if not current.redis_url:
        problems.append(
            "REDIS_URL is required for shared throttling"
        )

    if urlsplit(current.app_base_url).scheme != "https":
        problems.append("APP_BASE_URL must use HTTPS")

    if current.debug:
        problems.append("APP_DEBUG must be false")

    for origin in current.cors_origins:
        if urlsplit(origin).scheme != "https":
            problems.append(
                "CORS_ORIGINS must use HTTPS in production"
            )
            break

    if problems:
        raise RuntimeError(
            "Insecure production configuration: " + "; ".join(problems)
        )
