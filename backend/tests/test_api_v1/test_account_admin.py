from app.config.settings import settings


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
        json={"module": "chat", "provider_ids": ["mock", "openai"]},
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
