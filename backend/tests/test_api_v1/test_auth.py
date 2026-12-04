from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.auth.tokens import hash_token
from app.config.settings import settings
from app.db.models import AuthSession, EmailToken
from app.db.session import SessionLocal
from app.services.email import EmailDeliveryError


def _register_payload(email: str, password: str = "StrongPass123") -> dict:
    return {
        "email": email,
        "password": password,
        "display_name": "Unverified User",
        "date_of_birth": "2000-01-01",
        "accept_terms": True,
        "age_attestation": True,
    }


def test_registration_does_not_create_an_authenticated_session(client):
    email = "unverified@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email),
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "verification_required"
    assert payload["email"] == email
    assert payload["verification_token"]

    assert client.get("/api/v1/auth/me").status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123"},
    )
    assert login.status_code == 403
    assert login.json()["detail"] == "Email verification required."


def test_verification_enables_login(client):
    email = "verified@example.com"
    registered = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email),
    ).json()
    token = registered["verification_token"]

    verified = client.post(
        "/api/v1/auth/email/verify",
        json={"token": token},
    )
    assert verified.status_code == 200
    assert verified.json()["email"] == email

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["email_verified"] is True


def test_verification_token_is_single_use(client):
    registered = client.post(
        "/api/v1/auth/register",
        json=_register_payload("single-use@example.com"),
    ).json()
    token = registered["verification_token"]

    first = client.post(
        "/api/v1/auth/email/verify",
        json={"token": token},
    )
    assert first.status_code == 200

    second = client.post(
        "/api/v1/auth/email/verify",
        json={"token": token},
    )
    assert second.status_code == 400


def test_resend_invalidates_previous_verification_token(client):
    email = "resend@example.com"
    registered = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email),
    ).json()
    old_token = registered["verification_token"]

    resent = client.post(
        "/api/v1/auth/email/resend",
        json={"email": email},
    )
    assert resent.status_code == 202
    new_token = resent.json()["dev_token"]
    assert new_token and new_token != old_token

    old = client.post(
        "/api/v1/auth/email/verify",
        json={"token": old_token},
    )
    assert old.status_code == 400

    new = client.post(
        "/api/v1/auth/email/verify",
        json={"token": new_token},
    )
    assert new.status_code == 200


def test_resend_unknown_email_is_generic(client):
    response = client.post(
        "/api/v1/auth/email/resend",
        json={"email": "missing-resend@example.com"},
    )

    assert response.status_code == 202
    assert response.json()["dev_token"] is None


@pytest.mark.asyncio
async def test_expired_verification_token_is_rejected(client):
    registered = client.post(
        "/api/v1/auth/register",
        json=_register_payload("expired@example.com"),
    ).json()
    token = registered["verification_token"]

    async with SessionLocal() as db:
        result = await db.execute(
            select(EmailToken).where(
                EmailToken.token_hash == hash_token(token)
            )
        )
        email_token = result.scalar_one()
        email_token.expires_at = email_token.created_at - timedelta(minutes=1)
        await db.commit()

    response = client.post(
        "/api/v1/auth/email/verify",
        json={"token": token},
    )

    assert response.status_code == 400


def test_registration_reports_email_delivery_failure(client):
    class FailingSender:
        configured = True

        async def send(self, to, subject, text):
            raise EmailDeliveryError("internal smtp details")

    client.app.state.email_sender = FailingSender()

    response = client.post(
        "/api/v1/auth/register",
        json=_register_payload("smtp-failure@example.com"),
    )

    assert response.status_code == 503
    assert "could not be sent" in response.json()["detail"]
    assert "internal smtp details" not in response.text


def test_register_login_and_me(client, account):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    data = response.json()
    assert data["email"] == account.email
    assert data["role"] == "user"

    client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": account.csrf},
    )

    assert client.get("/api/v1/auth/me").status_code == 401

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": account.email.upper(),
            "password": account.password,
        },
    )

    assert response.status_code == 200
    assert response.json()["user"]["email"] == account.email


def test_register_rejects_underage_user(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "minor@example.com",
            "password": "StrongPass123",
            "date_of_birth": (
                date.today() - timedelta(days=365 * 17)
            ).isoformat(),
            "accept_terms": True,
            "age_attestation": True,
        },
    )

    assert response.status_code == 422
    assert "18 or older" in response.text


def test_register_accepts_newly_adult_user(client):
    today = date.today()
    adult_birthday = today.replace(year=today.year - 18)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "adult@example.com",
            "password": "StrongPass123",
            "date_of_birth": adult_birthday.isoformat(),
            "accept_terms": True,
            "age_attestation": True,
        },
    )

    assert response.status_code == 201


def test_register_requires_terms_and_age_attestation(client):
    for field in ("accept_terms", "age_attestation"):
        payload = {
            "email": f"{field}@example.com",
            "password": "StrongPass123",
            "date_of_birth": "2000-01-01",
            "accept_terms": True,
            "age_attestation": True,
        }
        payload[field] = False

        response = client.post(
            "/api/v1/auth/register",
            json=payload,
        )

        assert response.status_code == 422


def test_register_validation_does_not_echo_password(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@example.com",
            "password": "zq7",
            "date_of_birth": "2000-01-01",
            "accept_terms": True,
            "age_attestation": True,
        },
    )

    assert response.status_code == 422
    assert "zq7" not in response.text
    assert "input" not in response.json()["detail"][0]


def test_register_duplicate_email_is_generic(client, account):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": account.email,
            "password": "StrongPass123",
            "date_of_birth": "2000-01-01",
            "accept_terms": True,
            "age_attestation": True,
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "verification_required"
    assert payload["email"] == account.email
    assert payload["verification_token"] is None


def test_registration_does_not_distinguish_new_or_existing_in_production(
    client,
    account,
    monkeypatch,
):
    monkeypatch.setattr(settings, "expose_dev_tokens", False)

    existing = client.post(
        "/api/v1/auth/register",
        json={
            "email": account.email,
            "password": "StrongPass123",
            "date_of_birth": "2000-01-01",
            "accept_terms": True,
            "age_attestation": True,
        },
    )
    new = client.post(
        "/api/v1/auth/register",
        json=_register_payload("brand-new-enum@example.com"),
    )

    assert existing.status_code == new.status_code == 201
    assert existing.json()["status"] == new.json()["status"]
    assert existing.json()["verification_token"] is None
    assert new.json()["verification_token"] is None
    assert "user" not in existing.json()
    assert "user" not in new.json()


def test_registration_can_be_disabled(client, monkeypatch):
    monkeypatch.setattr(settings, "allow_public_registration", False)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "disabled@example.com",
            "password": "StrongPass123",
            "date_of_birth": "2000-01-01",
            "accept_terms": True,
            "age_attestation": True,
        },
    )

    assert response.status_code == 403


def test_login_uses_generic_error(client, account):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": account.email,
            "password": "WrongPassword123",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."

    unknown = client.post(
        "/api/v1/auth/login",
        json={
            "email": "missing@example.com",
            "password": "WrongPassword123",
        },
    )

    assert unknown.status_code == 401
    assert unknown.json()["detail"] == "Invalid email or password."


def test_state_changes_require_csrf(client, account):
    response = client.post(
        "/api/v1/conversations",
        json={"module": "chat", "provider_ids": ["mock"]},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "CSRF validation failed."


def test_authentication_is_required(client):
    for path in (
        "/api/v1/auth/me",
        "/api/v1/conversations",
        "/api/v1/usage",
        "/api/v1/account",
    ):
        assert client.get(path).status_code == 401


def test_password_reset_token_is_single_use(client, account):
    response = client.post(
        "/api/v1/auth/password/forgot",
        json={"email": account.email},
    )

    assert response.status_code == 202
    token = response.json()["dev_token"]
    assert token

    reset = client.post(
        "/api/v1/auth/password/reset",
        json={
            "token": token,
            "new_password": "NewStrongPass456",
        },
    )
    assert reset.status_code == 200

    reused = client.post(
        "/api/v1/auth/password/reset",
        json={
            "token": token,
            "new_password": "AnotherPass789",
        },
    )
    assert reused.status_code == 400

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": account.email,
            "password": "NewStrongPass456",
        },
    )
    assert login.status_code == 200


def test_login_bruteforce_is_throttled(client):
    email = "throttle@example.com"

    for _ in range(10):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPassword123"},
        )
        assert response.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword123"},
    )

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]


def test_password_reset_requests_are_throttled(client):
    email = "reset-throttle@example.com"

    for _ in range(settings.password_reset_max_requests):
        response = client.post(
            "/api/v1/auth/password/forgot",
            json={"email": email},
        )
        assert response.status_code == 202

    blocked = client.post(
        "/api/v1/auth/password/forgot",
        json={"email": email},
    )

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]


def test_password_reset_completion_is_throttled(client):
    token = "invalid-" + ("x" * 40)

    for _ in range(settings.password_reset_max_requests):
        response = client.post(
            "/api/v1/auth/password/reset",
            json={
                "token": token,
                "new_password": "NewStrongPass456",
            },
        )
        assert response.status_code == 400

    blocked = client.post(
        "/api/v1/auth/password/reset",
        json={
            "token": token,
            "new_password": "NewStrongPass456",
        },
    )

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]


def test_email_resend_requests_are_throttled(client):
    email = "resend-throttle@example.com"

    for _ in range(settings.email_resend_max_requests):
        response = client.post(
            "/api/v1/auth/email/resend",
            json={"email": email},
        )
        assert response.status_code == 202

    blocked = client.post(
        "/api/v1/auth/email/resend",
        json={"email": email},
    )

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]


def test_password_reset_revokes_existing_sessions(client, account):
    response = client.post(
        "/api/v1/auth/password/forgot",
        json={"email": account.email},
    )
    token = response.json()["dev_token"]

    reset = client.post(
        "/api/v1/auth/password/reset",
        json={
            "token": token,
            "new_password": "NewStrongPass456",
        },
    )
    assert reset.status_code == 200

    assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.asyncio
async def test_expired_password_reset_token_is_rejected(client, account):
    response = client.post(
        "/api/v1/auth/password/forgot",
        json={"email": account.email},
    )
    token = response.json()["dev_token"]

    async with SessionLocal() as db:
        result = await db.execute(
            select(EmailToken).where(
                EmailToken.token_hash == hash_token(token)
            )
        )
        reset_token = result.scalar_one()
        reset_token.expires_at = (
            reset_token.created_at - timedelta(minutes=1)
        )
        await db.commit()

    reset = client.post(
        "/api/v1/auth/password/reset",
        json={
            "token": token,
            "new_password": "NewStrongPass456",
        },
    )

    assert reset.status_code == 400


def test_untrusted_origin_is_rejected(client, account):
    response = client.post(
        "/api/v1/auth/login",
        headers={"Origin": "https://evil.example"},
        json={
            "email": account.email,
            "password": account.password,
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Untrusted request origin."


def test_session_cookie_has_security_flags(client, account):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": account.email,
            "password": account.password,
        },
    )

    cookies = response.headers.get_list("set-cookie")
    session_cookie = next(
        cookie
        for cookie in cookies
        if cookie.startswith(f"{settings.session_cookie_name}=")
    )

    assert "HttpOnly" in session_cookie
    assert "SameSite=lax" in session_cookie
    assert "Path=/" in session_cookie


@pytest.mark.asyncio
async def test_session_activity_is_persisted(client, account):
    token = client.cookies.get(settings.session_cookie_name)
    assert token

    async with SessionLocal() as db:
        result = await db.execute(
            select(AuthSession).where(
                AuthSession.token_hash == hash_token(token)
            )
        )
        session = result.scalar_one()
        stale = session.created_at - timedelta(hours=1)
        session.last_seen_at = stale
        await db.commit()
        session_id = session.id

    assert client.get("/api/v1/auth/me").status_code == 200

    async with SessionLocal() as db:
        refreshed = await db.get(AuthSession, session_id)
        assert refreshed is not None
        assert refreshed.last_seen_at > stale


@pytest.mark.asyncio
async def test_expired_session_is_rejected(client, account):
    token = client.cookies.get(settings.session_cookie_name)
    assert token

    async with SessionLocal() as db:
        result = await db.execute(
            select(AuthSession).where(
                AuthSession.token_hash == hash_token(token)
            )
        )
        session = result.scalar_one()
        session.expires_at = session.created_at - timedelta(minutes=1)
        await db.commit()

    assert client.get("/api/v1/auth/me").status_code == 401


def test_security_headers_and_request_id(client):
    response = client.get("/api/v1/system/health")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-permitted-cross-domain-policies"] == "none"
    assert "default-src 'none'" in response.headers["content-security-policy"]
    assert response.headers["x-request-id"]


def test_oversized_body_is_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "large@example.com",
            "password": "x" * 2_100_000,
        },
    )

    assert response.status_code == 413


def test_daily_quota_is_enforced(
    client,
    account,
    monkeypatch,
    secondary_provider,
):
    monkeypatch.setattr(settings, "daily_request_quota", 2)
    provider_id = secondary_provider.provider_name

    created = client.post(
        "/api/v1/conversations",
        json={
            "module": "chat",
            "provider_ids": ["mock", provider_id],
        },
        headers={"X-CSRF-Token": account.csrf},
    )
    conversation_id = created.json()["id"]

    first = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "message": "Quota test one",
            "provider_ids": ["mock", provider_id],
        },
        headers={"X-CSRF-Token": account.csrf},
    )
    assert first.status_code == 200

    second = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "message": "Quota test two",
            "provider_ids": ["mock", provider_id],
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert second.status_code == 429
    assert second.headers["retry-after"]


def test_per_minute_rate_limit_is_enforced(
    client,
    account,
    monkeypatch,
    secondary_provider,
):
    monkeypatch.setattr(settings, "rate_limit_per_minute", 1)
    provider_id = secondary_provider.provider_name

    created = client.post(
        "/api/v1/conversations",
        json={
            "module": "chat",
            "provider_ids": ["mock", provider_id],
        },
        headers={"X-CSRF-Token": account.csrf},
    )
    conversation_id = created.json()["id"]

    response = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "message": "Rate limit test",
            "provider_ids": ["mock", provider_id],
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"


def test_legacy_endpoints_remain_compatible(client):
    response = client.post(
        "/api/chat",
        json={"message": "Legacy hello", "provider": "mock"},
    )

    assert response.status_code == 200
    assert response.json()["provider"] == "mock"

    multi = client.post(
        "/api/chat/multi",
        json={
            "message": "Legacy hello",
            "providers": ["mock", "openai"],
        },
    )

    assert multi.status_code == 200
    assert multi.json()["total"] == 2


def test_legacy_endpoints_can_be_disabled(client, monkeypatch):
    monkeypatch.setattr(settings, "enable_legacy_api", False)

    single = client.post(
        "/api/chat",
        json={"message": "Legacy hello", "provider": "mock"},
    )
    multi = client.post(
        "/api/chat/multi",
        json={"message": "Legacy hello", "providers": ["mock", "openai"]},
    )

    assert single.status_code == 404
    assert multi.status_code == 404


def test_disabled_registration_does_not_reveal_existing_email(
    client,
    account,
    monkeypatch,
):
    monkeypatch.setattr(settings, "allow_public_registration", False)

    payload = {
        "email": account.email,
        "password": "AnotherStrongPass123",
        "display_name": "Existing",
        "date_of_birth": "2000-01-01",
        "accept_terms": True,
        "age_attestation": True,
    }
    existing = client.post("/api/v1/auth/register", json=payload)

    payload["email"] = "unknown-registration@example.com"
    unknown = client.post("/api/v1/auth/register", json=payload)

    assert existing.status_code == 403
    assert unknown.status_code == 403
    assert existing.json() == unknown.json()
