"""Shared API test configuration."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

TEST_DB_PATH = Path(tempfile.gettempdir()) / "ai_universe_test.db"

if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["APP_ENV"] = "testing"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB_PATH}"
os.environ["AUTO_CREATE_SCHEMA"] = "true"
os.environ["ALLOW_PUBLIC_REGISTRATION"] = "true"
os.environ["EXPOSE_DEV_TOKENS"] = "true"
os.environ["ENABLE_LEGACY_API"] = "true"
os.environ["SESSION_COOKIE_SECURE"] = "false"
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["DAILY_REQUEST_QUOTA"] = "1000"
os.environ["REGISTRATION_IP_MAX_REQUESTS"] = "1000"
os.environ["BOOTSTRAP_ADMIN_EMAIL"] = "admin@example.com"
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "AdminPassword123"
os.environ["BOOTSTRAP_ADMIN_DATE_OF_BIRTH"] = "1990-01-01"

# Keep provider tests isolated from local .env credentials.
os.environ["AI_UNIVERSE_OPENAI_ENABLED"] = "false"
os.environ["AI_UNIVERSE_OPENAI_API_KEY"] = ""

from app.main import app  # noqa: E402
from app.providers.base import BaseProvider  # noqa: E402
from app.providers.models import (  # noqa: E402
    ProviderRequest,
    ProviderResponse,
)
from app.providers.registry import registry  # noqa: E402


SECONDARY_PROVIDER_ID = "test-secondary"


class SecondaryTestProvider(BaseProvider):
    """Deterministic registered provider used by API tests."""

    provider_name = SECONDARY_PROVIDER_ID
    model_name = "test-secondary-v1"

    async def chat(self, message: str) -> str:
        return f"Secondary reply: {message}"

    async def generate(
        self,
        request: ProviderRequest,
    ) -> ProviderResponse:
        return ProviderResponse(
            content=f"Secondary reply: {request.message}",
            provider=self.provider_name,
            model=request.model or self.model_name,
        )


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def register(
    client: TestClient,
    *,
    email: str | None = None,
    password: str = "StrongPass123",
) -> SimpleNamespace:
    import uuid

    resolved_email = email or f"user-{uuid.uuid4().hex}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": resolved_email,
            "password": password,
            "display_name": "Test User",
            "date_of_birth": "2000-01-01",
            "accept_terms": True,
            "age_attestation": True,
        },
    )

    assert response.status_code == 201, response.text
    data = response.json()
    verification_token = data.get("verification_token")

    assert verification_token, "Tests require EXPOSE_DEV_TOKENS=true"

    verified = client.post(
        "/api/v1/auth/email/verify",
        json={"token": verification_token},
    )
    assert verified.status_code == 200, verified.text

    login = client.post(
        "/api/v1/auth/login",
        json={"email": resolved_email, "password": password},
    )
    assert login.status_code == 200, login.text
    login_data = login.json()

    return SimpleNamespace(
        email=resolved_email,
        password=password,
        csrf=login_data["csrf_token"],
        user=login_data["user"],
    )


def csrf_headers(account: SimpleNamespace) -> dict[str, str]:
    return {"X-CSRF-Token": account.csrf}


@pytest.fixture
def account(client):
    return register(client)


@pytest.fixture
def secondary_provider(client):
    provider = SecondaryTestProvider()
    registry.register(provider)

    try:
        yield provider
    finally:
        registry.unregister(provider.provider_name)


@pytest.fixture
def register_user(client):
    def _register(**kwargs):
        return register(client, **kwargs)

    return _register


@pytest.fixture
def admin_account(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "admin@example.com",
            "password": "AdminPassword123",
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()

    return SimpleNamespace(
        email="admin@example.com",
        password="AdminPassword123",
        csrf=data["csrf_token"],
        user=data["user"],
    )
