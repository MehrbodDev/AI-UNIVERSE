from datetime import timedelta

import pytest
from sqlalchemy import select

from app.auth.tokens import hash_token
from app.db.models import Invitation
from app.db.session import SessionLocal


def _invite(client, admin, email, role="user"):
    response = client.post(
        "/api/v1/admin/invitations",
        json={"email": email, "role": role},
        headers={"X-CSRF-Token": admin.csrf},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _accept_payload(token, password="StrongPass123"):
    return {
        "token": token,
        "password": password,
        "date_of_birth": "2000-01-01",
        "accept_terms": True,
        "age_attestation": True,
    }


def test_admin_invitation_creates_verified_account(client, admin_account):
    invitation = _invite(
        client,
        admin_account,
        "invited@example.com",
    )
    assert invitation["dev_token"]

    accepted = client.post(
        "/api/v1/auth/accept-invite",
        json=_accept_payload(invitation["dev_token"]),
    )
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["email"] == "invited@example.com"
    assert accepted.json()["email_verified"] is True

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "invited@example.com",
            "password": "StrongPass123",
        },
    )
    assert login.status_code == 200


def test_invitation_is_single_use(client, admin_account):
    invitation = _invite(
        client,
        admin_account,
        "single-invite@example.com",
    )
    token = invitation["dev_token"]

    first = client.post(
        "/api/v1/auth/accept-invite",
        json=_accept_payload(token),
    )
    assert first.status_code == 201

    second = client.post(
        "/api/v1/auth/accept-invite",
        json=_accept_payload(token),
    )
    assert second.status_code == 400


def test_admin_can_revoke_invitation(client, admin_account):
    invitation = _invite(
        client,
        admin_account,
        "revoked-invite@example.com",
    )

    revoked = client.delete(
        f"/api/v1/admin/invitations/{invitation['id']}",
        headers={"X-CSRF-Token": admin_account.csrf},
    )
    assert revoked.status_code == 200

    accepted = client.post(
        "/api/v1/auth/accept-invite",
        json=_accept_payload(invitation["dev_token"]),
    )
    assert accepted.status_code == 400


@pytest.mark.asyncio
async def test_expired_invitation_is_rejected(client, admin_account):
    invitation = _invite(
        client,
        admin_account,
        "expired-invite@example.com",
    )

    async with SessionLocal() as db:
        result = await db.execute(
            select(Invitation).where(
                Invitation.token_hash
                == hash_token(invitation["dev_token"])
            )
        )
        record = result.scalar_one()
        record.expires_at = record.created_at - timedelta(minutes=1)
        await db.commit()

    accepted = client.post(
        "/api/v1/auth/accept-invite",
        json=_accept_payload(invitation["dev_token"]),
    )
    assert accepted.status_code == 400


def test_non_admin_cannot_create_invitation(client, account):
    response = client.post(
        "/api/v1/admin/invitations",
        json={"email": "blocked@example.com"},
        headers={"X-CSRF-Token": account.csrf},
    )
    assert response.status_code == 403


def test_admin_invitation_rejects_existing_user(client, admin_account):
    response = client.post(
        "/api/v1/admin/invitations",
        json={"email": admin_account.email},
        headers={"X-CSRF-Token": admin_account.csrf},
    )

    assert response.status_code == 409
