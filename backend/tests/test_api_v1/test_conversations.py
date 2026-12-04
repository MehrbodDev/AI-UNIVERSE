import pytest
from fastapi.testclient import TestClient

from app.main import app


SECONDARY_PROVIDER_ID = "test-secondary"


@pytest.fixture(autouse=True)
def _registered_secondary_provider(secondary_provider):
    return secondary_provider


def _create(
    client,
    csrf,
    *,
    module="chat",
    providers=("mock", SECONDARY_PROVIDER_ID),
):
    response = client.post(
        "/api/v1/conversations",
        json={
            "module": module,
            "provider_ids": list(providers),
        },
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 201, response.text
    return response.json()


def _send(
    client,
    csrf,
    conversation_id,
    message="Hello",
    *,
    providers=("mock", SECONDARY_PROVIDER_ID),
):
    return client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={
            "message": message,
            "provider_ids": list(providers),
        },
        headers={"X-CSRF-Token": csrf},
    )


def test_conversation_is_persisted_with_independent_results(
    client,
    account,
):
    conversation = _create(client, account.csrf)
    response = _send(client, account.csrf, conversation["id"])

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["results"]) == 2
    assert payload["results"][0]["provider"] == "mock"
    assert payload["results"][0]["status"] == "success"
    assert payload["results"][1]["provider"] == SECONDARY_PROVIDER_ID
    assert payload["results"][1]["status"] == "success"

    detail = client.get(
        f"/api/v1/conversations/{conversation['id']}"
    )

    assert detail.status_code == 200
    messages = detail.json()["messages"]
    assert len(messages) == 3
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Hello"
    assert messages[1]["role"] == "assistant"
    assert messages[2]["role"] == "assistant"

    usage = client.get("/api/v1/usage").json()
    assert usage["requests_today"] >= 2
    assert {item["provider"] for item in usage["providers"]} >= {
        "mock",
        SECONDARY_PROVIDER_ID,
    }


def test_chat_requires_two_providers_when_two_are_registered(
    client,
    account,
    monkeypatch,
):
    conversation = _create(
        client,
        account.csrf,
        providers=("mock",),
    )
    monkeypatch.setattr(
        "app.services.conversations._registered_provider_count",
        lambda: 2,
    )

    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"message": "Hello", "provider_ids": ["mock"]},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 400


def test_chat_can_use_one_provider_when_only_one_is_reported_available(
    client,
    account,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.conversations._registered_provider_count",
        lambda: 1,
    )
    conversation = _create(
        client,
        account.csrf,
        providers=("mock",),
    )

    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"message": "Hello", "provider_ids": ["mock"]},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 200
    assert response.json()["results"][0]["status"] == "success"


def test_conversation_ownership_is_enforced(
    client,
    account,
    register_user,
):
    conversation = _create(client, account.csrf)

    register_user()

    response = client.get(
        f"/api/v1/conversations/{conversation['id']}"
    )

    assert response.status_code == 404


def test_conversation_update_search_and_delete(client, account):
    conversation = _create(client, account.csrf)
    _send(client, account.csrf, conversation["id"], "Searchable topic")

    response = client.patch(
        f"/api/v1/conversations/{conversation['id']}",
        json={"title": "Renamed conversation"},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Renamed conversation"

    listed = client.get(
        "/api/v1/conversations",
        params={"search": "Renamed"},
    ).json()

    assert listed["total"] == 1
    assert listed["conversations"][0]["id"] == conversation["id"]

    filtered = client.get(
        "/api/v1/conversations",
        params={"module": "arena"},
    ).json()
    assert filtered["total"] == 0

    deleted = client.delete(
        f"/api/v1/conversations/{conversation['id']}",
        headers={"X-CSRF-Token": account.csrf},
    )
    assert deleted.status_code == 200

    missing = client.get(
        f"/api/v1/conversations/{conversation['id']}"
    )
    assert missing.status_code == 404


def test_retry_failed_provider_request(client, account):
    conversation = _create(client, account.csrf)
    _send(client, account.csrf, conversation["id"], "Retry me")

    detail = client.get(
        f"/api/v1/conversations/{conversation['id']}"
    ).json()
    user_message = next(
        message
        for message in detail["messages"]
        if message["role"] == "user"
    )

    response = client.post(
        (
            f"/api/v1/conversations/{conversation['id']}"
            f"/messages/{user_message['id']}/retry"
        ),
        json={"provider_ids": ["mock"]},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 200
    assert response.json()["results"][0]["status"] == "success"

    updated = client.get(
        f"/api/v1/conversations/{conversation['id']}"
    ).json()
    assert len(updated["messages"]) == 4
    assert updated["messages"][-1]["retry_of"] == user_message["id"]


def test_conversation_survives_a_new_application_lifespan(
    client,
    account,
):
    conversation = _create(client, account.csrf)
    _send(client, account.csrf, conversation["id"], "Persistence check")

    with TestClient(app) as restarted:
        login = restarted.post(
            "/api/v1/auth/login",
            json={
                "email": account.email,
                "password": account.password,
            },
        )
        assert login.status_code == 200

        response = restarted.get(
            f"/api/v1/conversations/{conversation['id']}"
        )

        assert response.status_code == 200
        assert len(response.json()["messages"]) == 3


def test_store_history_preference_skips_message_content(
    client,
    account,
):
    response = client.patch(
        "/api/v1/account/preferences",
        json={"store_history": False},
        headers={"X-CSRF-Token": account.csrf},
    )
    assert response.status_code == 200

    conversation = _create(client, account.csrf)
    _send(client, account.csrf, conversation["id"], "Do not store this")

    detail = client.get(
        f"/api/v1/conversations/{conversation['id']}"
    ).json()

    assert detail["messages"] == []

    usage = client.get("/api/v1/usage").json()
    assert usage["requests_today"] >= 2


def test_modules_apply_server_side_prompts(client, account):
    conversation = _create(
        client,
        account.csrf,
        module="research",
        providers=("mock",),
    )

    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"message": "Research question", "provider_ids": ["mock"]},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 200
    reply = response.json()["results"][0]["reply"]
    assert "Research Lab assistant" in reply
    assert "Research question" in reply


def test_multi_turn_conversation_sends_prior_user_context(
    client,
    account,
):
    conversation = _create(
        client,
        account.csrf,
        module="research",
        providers=("mock",),
    )

    first = _send(
        client,
        account.csrf,
        conversation["id"],
        "First research turn",
        providers=("mock",),
    )
    assert first.status_code == 200
    assert first.json()["results"][0]["status"] == "success"

    second = _send(
        client,
        account.csrf,
        conversation["id"],
        "Follow-up research turn",
        providers=("mock",),
    )

    assert second.status_code == 200
    reply = second.json()["results"][0]["reply"]
    assert "Earlier user messages:" in reply
    assert "First research turn" in reply
    assert "Follow-up research turn" in reply


def test_retry_uses_context_before_the_original_user_message(
    client,
    account,
):
    conversation = _create(
        client,
        account.csrf,
        module="research",
        providers=("mock",),
    )
    _send(
        client,
        account.csrf,
        conversation["id"],
        "Context before retry",
        providers=("mock",),
    )
    _send(
        client,
        account.csrf,
        conversation["id"],
        "Message to retry",
        providers=("mock",),
    )

    detail = client.get(
        f"/api/v1/conversations/{conversation['id']}"
    ).json()
    source = [
        message
        for message in detail["messages"]
        if message["role"] == "user"
    ][1]

    response = client.post(
        (
            f"/api/v1/conversations/{conversation['id']}"
            f"/messages/{source['id']}/retry"
        ),
        json={"provider_ids": ["mock"]},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 200
    reply = response.json()["results"][0]["reply"]
    context = reply.split("Earlier user messages:", 1)[1]
    assert "Context before retry" in context
    assert "Message to retry" not in context


def test_history_preference_disables_prior_context(client, account):
    preference = client.patch(
        "/api/v1/account/preferences",
        json={"store_history": False},
        headers={"X-CSRF-Token": account.csrf},
    )
    assert preference.status_code == 200

    conversation = _create(
        client,
        account.csrf,
        module="research",
        providers=("mock",),
    )
    _send(
        client,
        account.csrf,
        conversation["id"],
        "Do not retain this turn",
        providers=("mock",),
    )

    response = _send(
        client,
        account.csrf,
        conversation["id"],
        "Fresh turn without history",
        providers=("mock",),
    )

    assert response.status_code == 200
    reply = response.json()["results"][0]["reply"]
    assert "Earlier user messages:" not in reply
    assert "Do not retain this turn" not in reply


def test_conversation_context_ownership_is_enforced_for_send(
    client,
    account,
    register_user,
):
    conversation = _create(client, account.csrf)
    _send(
        client,
        account.csrf,
        conversation["id"],
        "Private first turn",
        providers=("mock",),
    )
    other = register_user()

    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={
            "message": "Attempt to read another user's context",
            "provider_ids": ["mock"],
        },
        headers={"X-CSRF-Token": other.csrf},
    )

    assert response.status_code == 404


def test_unregistered_provider_cannot_be_selected(client, account):
    response = client.post(
        "/api/v1/conversations",
        json={
            "module": "chat",
            "provider_ids": ["mock", "openai"],
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 400
    assert "not registered" in response.json()["detail"]


def test_unregistered_provider_cannot_be_sent_to(client, account):
    conversation = _create(client, account.csrf)

    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={
            "message": "Unavailable provider",
            "provider_ids": ["mock", "openai"],
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 400
    assert "not registered" in response.json()["detail"]


def test_arbitrary_model_override_is_rejected(client, account):
    conversation = _create(client, account.csrf)

    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={
            "message": "Model override",
            "provider_ids": ["mock"],
            "model": "unconfigured-model",
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 400
    assert "model is not configured" in response.json()["detail"]
