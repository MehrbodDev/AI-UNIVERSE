import pytest
from sqlalchemy import select

from app.db.models import AuditEvent
from app.db.session import SessionLocal


@pytest.mark.asyncio
async def test_login_success_is_audited(client, account):
    async with SessionLocal() as db:
        result = await db.execute(
            select(AuditEvent).where(
                AuditEvent.action == "auth.login_succeeded",
                AuditEvent.user_id.is_not(None),
            )
        )
        events = result.scalars().all()

    assert events


@pytest.mark.asyncio
async def test_failed_login_is_audited_without_sensitive_data(client):
    email = "audit-missing@example.com"
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword123"},
    )
    assert response.status_code == 401

    async with SessionLocal() as db:
        result = await db.execute(
            select(AuditEvent).where(
                AuditEvent.action == "auth.login_failed"
            )
        )
        events = result.scalars().all()

    assert events
    serialized = str([event.extra for event in events])
    assert email not in serialized
    assert "WrongPassword123" not in serialized


@pytest.mark.asyncio
async def test_password_reset_request_is_audited(client, account):
    response = client.post(
        "/api/v1/auth/password/forgot",
        json={"email": account.email},
    )
    assert response.status_code == 202
    token = response.json()["dev_token"]

    async with SessionLocal() as db:
        result = await db.execute(
            select(AuditEvent).where(
                AuditEvent.action
                == "account.password_reset_requested",
                AuditEvent.user_id.is_not(None),
            )
        )
        events = result.scalars().all()

    assert events
    serialized = str([event.extra for event in events])
    assert token not in serialized
    assert account.email not in serialized
