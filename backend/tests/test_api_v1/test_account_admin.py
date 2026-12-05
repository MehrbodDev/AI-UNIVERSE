import pytest
from sqlalchemy import select

from app.auth.tokens import hash_token
from app.config.settings import settings
from app.db.models import AuthSession
from app.db.session import SessionLocal


def test_preferences_update_and_read(client, account):
    response = client.patch(
        "/api/v1/account/preferences",
        json={
            "theme": "light",
            "language": "fa",
            "store_history": True,
            "retention_days": 30,
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 200
    assert response.json()["theme"] == "light"
    assert response.json()["retention_days"] == 30

    fetched = client.get("/api/v1/account/preferences")
    assert fetched.status_code == 200
    assert fetched.json()["language"] == "fa"


def test_profile_update_and_sessions(client, account):
    updated = client.patch(
        "/api/v1/account",
        json={"display_name": "New Name"},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert updated.status_code == 200
    assert updated.json()["display_name"] == "New Name"

    sessions = client.get("/api/v1/account/sessions")
    assert sessions.status_code == 200
    assert len(sessions.json()) == 1
    assert sessions.json()[0]["current"] is True

    revoked = client.post(
        "/api/v1/account/sessions/revoke-others",
        headers={"X-CSRF-Token": account.csrf},
    )
    assert revoked.status_code == 200


def test_account_export_and_deletion(client, account):
    client.post(
        "/api/v1/conversations",
        json={"module": "chat", "provider_ids": ["mock"]},
        headers={"X-CSRF-Token": account.csrf},
    )

    export = client.get("/api/v1/account/export")

    assert export.status_code == 200
    assert export.json()["account"]["email"] == account.email
    assert export.json()["conversations"]

    deleted = client.request(
        "DELETE",
        "/api/v1/account",
        json={"password": account.password, "confirm": True},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert deleted.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": account.email,
            "password": account.password,
        },
    )
    assert login.status_code == 401


def test_admin_can_list_users_and_view_usage(
    client,
    admin_account,
):
    response = client.get("/api/v1/admin/users")

    assert response.status_code == 200
    assert response.json()["total"] >= 1

    usage = client.get("/api/v1/admin/usage")

    assert usage.status_code == 200
    assert usage.json()["users"] >= 1


def test_revoked_session_cookie_is_rejected(client, account):
    session_cookie = settings.session_cookie_name
    first_session_token = client.cookies.get(session_cookie)

    assert first_session_token

    second_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": account.email,
            "password": account.password,
        },
    )
    assert second_login.status_code == 200
    second_csrf = second_login.json()["csrf_token"]

    sessions = client.get("/api/v1/account/sessions").json()
    old_session = next(
        session for session in sessions if not session["current"]
    )

    revoked = client.delete(
        f"/api/v1/account/sessions/{old_session['id']}",
        headers={"X-CSRF-Token": second_csrf},
    )
    assert revoked.status_code == 200

    client.cookies.set(session_cookie, first_session_token)

    assert client.get("/api/v1/auth/me").status_code == 401


def test_non_admin_cannot_use_admin_routes(client, account):
    assert client.get("/api/v1/admin/users").status_code == 403
    assert client.get("/api/v1/admin/usage").status_code == 403


def test_admin_cannot_demote_self(client, admin_account):
    users = client.get("/api/v1/admin/users").json()["users"]
    admin = next(
        user for user in users if user["role"] == "admin"
    )

    response = client.patch(
        f"/api/v1/admin/users/{admin['id']}",
        json={"role": "user"},
        headers={"X-CSRF-Token": admin_account.csrf},
    )

    assert response.status_code == 400


def _login(client, email: str, password: str) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )

    assert response.status_code == 200, response.text
    return response.json()


def _admin_target(client, email: str) -> dict:
    listed = client.get("/api/v1/admin/users?limit=200")

    assert listed.status_code == 200, listed.text
    return next(
        user
        for user in listed.json()["users"]
        if user["email"] == email
    )


def test_admin_updates_revoke_sessions_only_when_access_is_removed(
    client,
    account,
    admin_account,
):
    """No-op admin edits must not silently sign the target user out.

    Sessions are only invalidated when the account is deactivated or an
    administrator is demoted, not on unrelated or identical updates.
    """

    cookie_name = settings.session_cookie_name

    _login(client, account.email, account.password)
    user_session = client.cookies.get(cookie_name)
    assert user_session

    admin_login = _login(
        client,
        admin_account.email,
        admin_account.password,
    )
    admin_session = client.cookies.get(cookie_name)
    assert admin_session and admin_session != user_session

    listed = client.get("/api/v1/admin/users?limit=200")
    assert listed.status_code == 200
    target = next(
        user
        for user in listed.json()["users"]
        if user["email"] == account.email
    )

    unchanged = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"role": "user"},
        headers={"X-CSRF-Token": admin_login["csrf_token"]},
    )
    assert unchanged.status_code == 200

    client.cookies.set(cookie_name, user_session)
    assert client.get("/api/v1/auth/me").status_code == 200

    client.cookies.set(cookie_name, admin_session)
    disabled = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"is_active": False},
        headers={"X-CSRF-Token": admin_login["csrf_token"]},
    )
    assert disabled.status_code == 200

    client.cookies.set(cookie_name, user_session)
    assert client.get("/api/v1/auth/me").status_code == 401

    # The old cookie must stay invalid after the account is re-enabled. This
    # is the difference between "inactive account is rejected" and
    # "the session was actually revoked".
    client.cookies.set(cookie_name, admin_session)
    enabled = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"is_active": True},
        headers={"X-CSRF-Token": admin_login["csrf_token"]},
    )
    assert enabled.status_code == 200
    assert enabled.json()["is_active"] is True

    client.cookies.set(cookie_name, user_session)
    assert client.get("/api/v1/auth/me").status_code == 401

    # The restored account can still authenticate with a fresh login.
    client.cookies.clear()
    _login(client, account.email, account.password)
    assert client.get("/api/v1/auth/me").status_code == 200


async def _session_is_revoked(token: str) -> bool:
    async with SessionLocal() as db:
        result = await db.execute(
            select(AuthSession).where(
                AuthSession.token_hash == hash_token(token)
            )
        )
        return result.scalar_one().revoked_at is not None


@pytest.mark.asyncio
async def test_admin_deactivation_revokes_session_rows(
    client,
    account,
    admin_account,
):
    cookie_name = settings.session_cookie_name

    _login(client, account.email, account.password)
    user_session = client.cookies.get(cookie_name)
    assert user_session

    admin_login = _login(
        client,
        admin_account.email,
        admin_account.password,
    )
    target = _admin_target(client, account.email)

    disabled = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"is_active": False},
        headers={"X-CSRF-Token": admin_login["csrf_token"]},
    )
    assert disabled.status_code == 200

    assert await _session_is_revoked(user_session) is True


@pytest.mark.asyncio
async def test_admin_demotion_revokes_target_sessions(
    client,
    account,
    admin_account,
):
    cookie_name = settings.session_cookie_name

    _login(client, account.email, account.password)
    user_session = client.cookies.get(cookie_name)
    assert user_session

    admin_login = _login(
        client,
        admin_account.email,
        admin_account.password,
    )
    headers = {"X-CSRF-Token": admin_login["csrf_token"]}
    target = _admin_target(client, account.email)

    promoted = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"role": "admin"},
        headers=headers,
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"

    # Promotion grants access; it must not invalidate the existing session.
    assert await _session_is_revoked(user_session) is False

    demoted = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"role": "user"},
        headers=headers,
    )
    assert demoted.status_code == 200
    assert demoted.json()["role"] == "user"

    assert await _session_is_revoked(user_session) is True


def test_inactive_admin_can_be_cleaned_up_with_one_active_admin(
    client,
    account,
    admin_account,
):
    admin_login = _login(
        client,
        admin_account.email,
        admin_account.password,
    )
    headers = {"X-CSRF-Token": admin_login["csrf_token"]}
    target = _admin_target(client, account.email)

    promoted = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"role": "admin"},
        headers=headers,
    )
    assert promoted.status_code == 200

    deactivated = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"is_active": False},
        headers=headers,
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    # The target is now an inactive administrator, and the acting
    # administrator is the only active one. A no-op update must not be
    # mistaken for removing the last active administrator.
    unchanged = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={},
        headers=headers,
    )
    assert unchanged.status_code == 200

    cleaned = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"role": "user"},
        headers=headers,
    )
    assert cleaned.status_code == 200
    assert cleaned.json()["role"] == "user"
    assert cleaned.json()["is_active"] is False


def test_null_role_and_active_inputs_preserve_state_and_sessions(
    client,
    account,
    admin_account,
):
    cookie_name = settings.session_cookie_name

    _login(client, account.email, account.password)
    user_session = client.cookies.get(cookie_name)
    assert user_session

    admin_login = _login(
        client,
        admin_account.email,
        admin_account.password,
    )
    target = _admin_target(client, account.email)

    updated = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"role": None, "is_active": None},
        headers={"X-CSRF-Token": admin_login["csrf_token"]},
    )
    assert updated.status_code == 200
    assert updated.json()["role"] == "user"
    assert updated.json()["is_active"] is True

    client.cookies.set(cookie_name, user_session)
    assert client.get("/api/v1/auth/me").status_code == 200


def test_null_self_update_preserves_admin_access(client, admin_account):
    target = _admin_target(client, admin_account.email)

    updated = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"role": None, "is_active": None},
        headers={"X-CSRF-Token": admin_account.csrf},
    )
    assert updated.status_code == 200
    assert updated.json()["role"] == "admin"
    assert client.get("/api/v1/admin/users").status_code == 200


def test_noop_admin_update_preserves_admin_session(client, admin_account):
    target = _admin_target(client, admin_account.email)

    updated = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"role": "admin"},
        headers={"X-CSRF-Token": admin_account.csrf},
    )
    assert updated.status_code == 200
    assert client.get("/api/v1/admin/users").status_code == 200


def test_admin_cannot_deactivate_self(client, admin_account):
    target = _admin_target(client, admin_account.email)

    response = client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"is_active": False},
        headers={"X-CSRF-Token": admin_account.csrf},
    )

    assert response.status_code == 400
