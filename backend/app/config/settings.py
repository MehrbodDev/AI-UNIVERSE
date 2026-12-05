
from __future__ import annotations

import os
import ipaddress
import json
import math
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import (
    BaseModel,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)


BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_ROOT / ".env"

load_dotenv(dotenv_path=ENV_FILE, override=False)


def parse_env_bool(value: str, variable_name: str) -> bool:
    normalized = value.strip().lower()

    if normalized == "true":
        return True

    if normalized == "false":
        return False

    raise ValueError(
        f"Environment variable {variable_name} must be 'true' or 'false'."
    )


def parse_env_optional_float(
    value: str | None,
    variable_name: str,
) -> float | None:
    if value is None or not value.strip():
        return None

    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(
            f"Environment variable {variable_name} must be a number."
        ) from None

    if not math.isfinite(parsed) or parsed < 0:
        raise ValueError(
            f"Environment variable {variable_name} must be a "
            "finite non-negative number."
        )

    return parsed


class AppSettings(BaseModel):
    app_name: str = "AI UNIVERSE"
    environment: str = "development"
    debug: bool = False
    api_timeout: float = Field(default=30.0, gt=0, le=300)

    database_url: str = "sqlite+aiosqlite:///./ai_universe.db"
    auto_create_schema: bool = False
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )
    trusted_hosts: list[str] = Field(default_factory=list)

    allow_public_registration: bool = False
    enable_legacy_api: bool = False
    password_min_length: int = Field(default=12, ge=8, le=256)
    app_base_url: str = "http://127.0.0.1:3000"

    session_cookie_name: str = "aiu_session"
    session_ttl_hours: int = Field(default=168, ge=1, le=720)
    session_cookie_secure: bool = False
    csrf_cookie_name: str = "aiu_csrf"

    redis_url: str | None = None
    login_max_failures: int = Field(default=10, ge=1, le=1000)
    login_window_seconds: int = Field(default=900, ge=30, le=86400)
    password_reset_max_requests: int = Field(default=5, ge=1, le=1000)
    email_resend_max_requests: int = Field(default=5, ge=1, le=1000)
    registration_ip_max_requests: int = Field(
        default=20,
        ge=1,
        le=10000,
    )
    registration_ip_window_seconds: int = Field(
        default=3600,
        ge=30,
        le=86400,
    )
    throttle_ip_max_requests: int = Field(default=30, ge=1, le=10000)
    throttle_window_seconds: int = Field(default=900, ge=30, le=86400)

    max_request_bytes: int = Field(default=2_000_000, ge=1024, le=10_000_000)
    max_message_chars: int = Field(default=10000, ge=1, le=100_000)
    max_response_chars: int = Field(default=100_000, ge=1, le=1_000_000)
    max_context_messages: int = Field(default=20, ge=0, le=100)
    max_context_chars: int = Field(
        default=40_000,
        ge=0,
        le=200_000,
    )
    provider_max_output_tokens: int = Field(
        default=1024,
        ge=1,
        le=32768,
    )
    rate_limit_per_minute: int = Field(default=30, ge=0, le=100_000)
    daily_request_quota: int = Field(default=200, ge=0, le=1_000_000)
    monthly_spend_limit_usd: float | None = None
    spend_reservation_ttl_seconds: int = Field(
        default=900,
        ge=30,
        le=86400,
    )
    provider_pricing: dict[str, dict[str, float]] = Field(
        default_factory=dict
    )

    expose_dev_tokens: bool = False

    email_backend: str = "disabled"
    email_from: str = "no-reply@ai-universe.local"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = True
    smtp_ssl: bool = False
    smtp_timeout: float = Field(default=10.0, gt=0, le=60)
    email_max_retries: int = Field(default=2, ge=1, le=5)

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("APP_ENV must be a string.")

        normalized = value.strip().lower()

        if normalized not in {
            "development",
            "testing",
            "staging",
            "production",
        }:
            raise ValueError(
                "APP_ENV must be development, testing, staging, or production."
            )

        return normalized

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Database URL must be a non-empty string.")

        normalized = value.strip()
        parsed = urlsplit(normalized)

        if parsed.scheme not in {"sqlite+aiosqlite", "postgresql+asyncpg"}:
            raise ValueError(
                "Database URL must use sqlite+aiosqlite or "
                "postgresql+asyncpg."
            )

        return normalized

    @field_validator("app_base_url")
    @classmethod
    def validate_app_base_url(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Application base URL must be non-empty.")

        normalized = value.strip().rstrip("/")
        parsed = urlsplit(normalized)

        if not parsed.scheme or not parsed.netloc:
            raise ValueError(
                "Application base URL must be an absolute URL."
            )

        if parsed.scheme not in {"http", "https"}:
            raise ValueError(
                "Application base URL must use HTTP or HTTPS."
            )

        if parsed.scheme == "http":
            hostname = (parsed.hostname or "").lower()

            try:
                is_loopback = ipaddress.ip_address(hostname).is_loopback
            except ValueError:
                is_loopback = False

            if hostname != "localhost" and not is_loopback:
                raise ValueError(
                    "HTTP application URLs are only allowed for localhost."
                )

        return normalized

    @field_validator("email_backend")
    @classmethod
    def validate_email_backend(cls, value: str) -> str:
        normalized = value.strip().lower()

        if normalized not in {"disabled", "console", "smtp"}:
            raise ValueError(
                "EMAIL_BACKEND must be disabled, console, or smtp."
            )

        return normalized

    @field_validator("email_from")
    @classmethod
    def validate_email_from(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized or "@" not in normalized:
            raise ValueError("EMAIL_FROM must be a valid email address.")

        return normalized

    @model_validator(mode="after")
    def validate_email_configuration(self) -> AppSettings:
        if self.email_backend == "smtp":
            if not self.smtp_host or not self.smtp_host.strip():
                raise ValueError(
                    "SMTP_HOST is required when EMAIL_BACKEND=smtp."
                )

            if self.smtp_starttls and self.smtp_ssl:
                raise ValueError(
                    "SMTP_STARTTLS and SMTP_SSL cannot both be enabled."
                )

        return self

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()

        if not normalized:
            return None

        parsed = urlsplit(normalized)

        if parsed.scheme not in {"redis", "rediss"} or not parsed.netloc:
            raise ValueError(
                "Redis URL must use redis:// or rediss:// with a host."
            )

        return normalized

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: list[str]) -> list[str]:
        normalized: list[str] = []

        for origin in value:
            if not isinstance(origin, str) or not origin.strip():
                raise ValueError(
                    "CORS origins must be non-empty strings."
                )

            candidate = origin.strip().rstrip("/")
            parsed = urlsplit(candidate)

            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("CORS origins must be absolute URLs.")

            if candidate not in normalized:
                normalized.append(candidate)

        return normalized

    @field_validator("trusted_hosts")
    @classmethod
    def validate_trusted_hosts(cls, value: list[str]) -> list[str]:
        normalized: list[str] = []

        for host in value:
            if not isinstance(host, str) or not host.strip():
                raise ValueError(
                    "Trusted hosts must be non-empty strings."
                )

            candidate = host.strip().lower()

            if candidate not in normalized:
                normalized.append(candidate)

        return normalized

    @field_validator("provider_pricing")
    @classmethod
    def validate_provider_pricing(
        cls,
        value: dict[str, dict[str, float]],
    ) -> dict[str, dict[str, float]]:
        normalized: dict[str, dict[str, float]] = {}

        for model, prices in value.items():
            if not isinstance(model, str) or not model.strip():
                raise ValueError(
                    "Pricing model names must be non-empty strings."
                )

            if not isinstance(prices, dict):
                raise ValueError(
                    "Pricing entries must be objects."
                )

            entry: dict[str, float] = {}

            for field in ("input_per_million", "output_per_million"):
                price = prices.get(field)

                if (
                    isinstance(price, bool)
                    or not isinstance(price, (int, float))
                    or not math.isfinite(price)
                    or price < 0
                ):
                    raise ValueError(
                        f"Pricing field '{field}' must be a finite "
                        "non-negative number."
                    )

                entry[field] = float(price)

            reserve = prices.get("reserve_usd")

            if reserve is not None:
                if (
                    isinstance(reserve, bool)
                    or not isinstance(reserve, (int, float))
                    or not math.isfinite(reserve)
                    or reserve <= 0
                ):
                    raise ValueError(
                        "Pricing field 'reserve_usd' must be a positive "
                        "finite number when present."
                    )

                entry["reserve_usd"] = float(reserve)

            normalized[model.strip()] = entry

        return normalized


def load_app_settings() -> AppSettings:
    environment = os.getenv("APP_ENV", "development").strip().lower()

    default_registration = (
        "true" if environment == "development" else "false"
    )

    trusted_hosts_env = os.getenv("TRUSTED_HOSTS")
    trusted_hosts = (
        [
            host.strip()
            for host in trusted_hosts_env.split(",")
            if host.strip()
        ]
        if trusted_hosts_env
        else []
    )

    cors_origins_env = os.getenv("CORS_ORIGINS")
    cors_origins = (
        [
            origin.strip()
            for origin in cors_origins_env.split(",")
            if origin.strip()
        ]
        if cors_origins_env
        else [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )

    pricing_raw = os.getenv("PROVIDER_PRICING_JSON")

    if pricing_raw and pricing_raw.strip():
        try:
            provider_pricing = json.loads(pricing_raw)
        except json.JSONDecodeError:
            raise ValueError(
                "Environment variable PROVIDER_PRICING_JSON must be "
                "valid JSON."
            ) from None

        if not isinstance(provider_pricing, dict):
            raise ValueError(
                "Environment variable PROVIDER_PRICING_JSON must be "
                "a JSON object."
            )
    else:
        provider_pricing = {}

    return AppSettings(
        environment=environment,
        debug=parse_env_bool(
            os.getenv("APP_DEBUG", "false"),
            "APP_DEBUG",
        ),
        api_timeout=os.getenv("API_TIMEOUT", "30"),
        database_url=os.getenv(
            "DATABASE_URL",
            "sqlite+aiosqlite:///./ai_universe.db",
        ),
        auto_create_schema=parse_env_bool(
            os.getenv("AUTO_CREATE_SCHEMA", "false"),
            "AUTO_CREATE_SCHEMA",
        ),
        cors_origins=cors_origins,
        trusted_hosts=trusted_hosts,
        allow_public_registration=parse_env_bool(
            os.getenv(
                "ALLOW_PUBLIC_REGISTRATION",
                default_registration,
            ),
            "ALLOW_PUBLIC_REGISTRATION",
        ),
        enable_legacy_api=parse_env_bool(
            os.getenv(
                "ENABLE_LEGACY_API",
                "true" if environment == "development" else "false",
            ),
            "ENABLE_LEGACY_API",
        ),
        password_min_length=os.getenv("PASSWORD_MIN_LENGTH", "12"),
        app_base_url=os.getenv(
            "APP_BASE_URL",
            "http://127.0.0.1:3000",
        ),
        session_cookie_name=os.getenv(
            "SESSION_COOKIE_NAME",
            (
                "__Host-aiu_session"
                if environment in {"production", "staging"}
                else "aiu_session"
            ),
        ),
        session_ttl_hours=os.getenv("SESSION_TTL_HOURS", "168"),
        session_cookie_secure=parse_env_bool(
            os.getenv("SESSION_COOKIE_SECURE", "false"),
            "SESSION_COOKIE_SECURE",
        ),
        csrf_cookie_name=os.getenv(
            "CSRF_COOKIE_NAME",
            (
                "__Host-aiu_csrf"
                if environment in {"production", "staging"}
                else "aiu_csrf"
            ),
        ),
        redis_url=os.getenv("REDIS_URL") or None,
        login_max_failures=os.getenv("LOGIN_MAX_FAILURES", "10"),
        login_window_seconds=os.getenv("LOGIN_WINDOW_SECONDS", "900"),
        password_reset_max_requests=os.getenv(
            "PASSWORD_RESET_MAX_REQUESTS",
            "5",
        ),
        email_resend_max_requests=os.getenv(
            "EMAIL_RESEND_MAX_REQUESTS",
            "5",
        ),
        registration_ip_max_requests=os.getenv(
            "REGISTRATION_IP_MAX_REQUESTS",
            "20",
        ),
        registration_ip_window_seconds=os.getenv(
            "REGISTRATION_IP_WINDOW_SECONDS",
            "3600",
        ),
        throttle_ip_max_requests=os.getenv(
            "THROTTLE_IP_MAX_REQUESTS",
            "30",
        ),
        throttle_window_seconds=os.getenv(
            "THROTTLE_WINDOW_SECONDS",
            "900",
        ),
        max_request_bytes=os.getenv(
            "MAX_REQUEST_BYTES",
            "2000000",
        ),
        max_message_chars=os.getenv(
            "MAX_MESSAGE_CHARS",
            "10000",
        ),
        max_response_chars=os.getenv(
            "MAX_RESPONSE_CHARS",
            "100000",
        ),
        max_context_messages=os.getenv(
            "MAX_CONTEXT_MESSAGES",
            "20",
        ),
        max_context_chars=os.getenv(
            "MAX_CONTEXT_CHARS",
            "40000",
        ),
        provider_max_output_tokens=os.getenv(
            "PROVIDER_MAX_OUTPUT_TOKENS",
            "1024",
        ),
        rate_limit_per_minute=os.getenv(
            "RATE_LIMIT_PER_MINUTE",
            "30",
        ),
        daily_request_quota=os.getenv(
            "DAILY_REQUEST_QUOTA",
            "200",
        ),
        monthly_spend_limit_usd=parse_env_optional_float(
            os.getenv("MONTHLY_SPEND_LIMIT_USD"),
            "MONTHLY_SPEND_LIMIT_USD",
        ),
        spend_reservation_ttl_seconds=os.getenv(
            "SPEND_RESERVATION_TTL_SECONDS",
            "900",
        ),
        provider_pricing=provider_pricing,
        expose_dev_tokens=parse_env_bool(
            os.getenv("EXPOSE_DEV_TOKENS", "false"),
            "EXPOSE_DEV_TOKENS",
        ),
        email_backend=os.getenv("EMAIL_BACKEND", "disabled"),
        email_from=os.getenv(
            "EMAIL_FROM",
            "no-reply@ai-universe.local",
        ),
        smtp_host=os.getenv("SMTP_HOST") or None,
        smtp_port=os.getenv("SMTP_PORT", "587"),
        smtp_username=os.getenv("SMTP_USERNAME") or None,
        smtp_password=os.getenv("SMTP_PASSWORD") or None,
        smtp_starttls=parse_env_bool(
            os.getenv("SMTP_STARTTLS", "true"),
            "SMTP_STARTTLS",
        ),
        smtp_ssl=parse_env_bool(
            os.getenv("SMTP_SSL", "false"),
            "SMTP_SSL",
        ),
        smtp_timeout=os.getenv("SMTP_TIMEOUT", "10"),
        email_max_retries=os.getenv("EMAIL_MAX_RETRIES", "2"),
    )


settings = load_app_settings()


class ProviderSettings(BaseModel):
    enabled: bool = False
    api_key: SecretStr | None = None
    base_url: str | None = None
    default_model: str | None = None
    timeout: float = Field(default=30.0, gt=0, le=300)

    @field_validator("api_key", mode="before")
    @classmethod
    def normalize_api_key(cls, value):
        if value is None:
            return None

        if isinstance(value, SecretStr):
            value = value.get_secret_value()

        if isinstance(value, str):
            normalized = value.strip()
            return normalized or None

        return value

    @field_validator("base_url", mode="before")
    @classmethod
    def validate_base_url(cls, value):
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValueError("Provider base URL must be a string.")

        normalized = value.strip()

        if not normalized:
            return None

        if any(character.isspace() for character in normalized):
            raise ValueError(
                "Provider base URL cannot contain whitespace."
            )

        if "?" in normalized or "#" in normalized:
            raise ValueError(
                "Provider base URL cannot contain a query or fragment."
            )

        try:
            parsed = urlsplit(normalized)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Provider base URL is invalid.") from exc

        if not parsed.scheme or not parsed.netloc or not hostname:
            raise ValueError(
                "Provider base URL must be an absolute URL."
            )

        if parsed.username is not None or parsed.password is not None:
            raise ValueError(
                "Provider base URL cannot contain credentials."
            )

        scheme = parsed.scheme.lower()

        if scheme == "https":
            pass
        elif scheme == "http":
            is_localhost = hostname.lower() == "localhost"

            try:
                is_loopback_ip = ipaddress.ip_address(hostname).is_loopback
            except ValueError:
                is_loopback_ip = False

            if not (is_localhost or is_loopback_ip):
                raise ValueError(
                    "HTTP is only allowed for local development URLs."
                )
        else:
            raise ValueError(
                "Provider base URL must use HTTPS."
            )

        if port is not None and not 1 <= port <= 65535:
            raise ValueError(
                "Provider base URL contains an invalid port."
            )

        return normalized

    @field_validator("default_model", mode="before")
    @classmethod
    def normalize_default_model(cls, value):
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValueError("Default model must be a string.")

        normalized = value.strip()
        return normalized or None

    @property
    def has_api_key(self) -> bool:
        """Return whether a non-empty API key is configured."""
        return self.api_key is not None
