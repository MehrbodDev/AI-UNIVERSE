def _upload(client, csrf, content=b"AI UNIVERSE notes about retrieval.", name="notes.txt"):
    return client.post(
        "/api/v1/knowledge/documents",
        files={"file": (name, content, "text/plain")},
        data={"title": "Research notes"},
        headers={"X-CSRF-Token": csrf},
    )


def test_knowledge_upload_list_search_and_delete(client, account):
    uploaded = _upload(client, account.csrf)

    assert uploaded.status_code == 200, uploaded.text
    document = uploaded.json()
    assert document["title"] == "Research notes"
    assert document["filename"] == "notes.txt"

    listed = client.get("/api/v1/knowledge/documents")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    search = client.get(
        "/api/v1/knowledge/documents",
        params={"search": "retrieval"},
    )
    assert search.json()["total"] == 1

    deleted = client.delete(
        f"/api/v1/knowledge/documents/{document['id']}",
        headers={"X-CSRF-Token": account.csrf},
    )
    assert deleted.status_code == 200
    assert client.get("/api/v1/knowledge/documents").json()["total"] == 0


def test_knowledge_ask_returns_grounded_answer_and_citations(
    client,
    account,
):
    _upload(
        client,
        account.csrf,
        content=(
            "AI UNIVERSE supports multiple providers. "
            "Mock is the internal testing provider."
        ),
    )

    response = client.post(
        "/api/v1/knowledge/ask",
        json={
            "question": "Which provider is used for testing?",
            "provider_id": "mock",
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["provider"] == "mock"
    assert payload["citations"]
    assert payload["citations"][0]["title"] == "Research notes"
    assert "Which provider is used for testing?" in payload["answer"]


def test_knowledge_accepts_content_type_parameters(client, account):
    response = client.post(
        "/api/v1/knowledge/documents",
        files={
            "file": (
                "notes.md",
                b"# Notes\n\nAI UNIVERSE",
                "text/markdown; charset=utf-8",
            )
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 200, response.text


def test_knowledge_rejects_unsupported_and_binary_files(client, account):
    unsupported = _upload(
        client,
        account.csrf,
        content=b"not allowed",
        name="malware.exe",
    )
    assert unsupported.status_code == 415

    binary = _upload(
        client,
        account.csrf,
        content=b"text\x00binary",
        name="binary.txt",
    )
    assert binary.status_code == 400


def test_knowledge_is_isolated_per_user(client, account, register_user):
    _upload(client, account.csrf)
    register_user()

    assert client.get("/api/v1/knowledge/documents").json()["total"] == 0


def test_agent_crud_and_run(client, account):
    created = client.post(
        "/api/v1/agents",
        json={
            "name": "Summarizer",
            "description": "Summarizes tasks",
            "instructions": "Be concise.",
            "provider_id": "mock",
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert created.status_code == 201, created.text
    agent = created.json()

    listed = client.get("/api/v1/agents")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    updated = client.patch(
        f"/api/v1/agents/{agent['id']}",
        json={"description": "Updated description"},
        headers={"X-CSRF-Token": account.csrf},
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Updated description"

    run = client.post(
        f"/api/v1/agents/{agent['id']}/run",
        json={"task": "Summarize the release notes."},
        headers={"X-CSRF-Token": account.csrf},
    )

    assert run.status_code == 200, run.text
    payload = run.json()
    assert payload["result"]["status"] == "success"
    assert payload["conversation_id"]

    conversation = client.get(
        f"/api/v1/conversations/{payload['conversation_id']}"
    )
    assert conversation.status_code == 200
    assert conversation.json()["module"] == "agents"

    deleted = client.delete(
        f"/api/v1/agents/{agent['id']}",
        headers={"X-CSRF-Token": account.csrf},
    )
    assert deleted.status_code == 200
    assert client.get("/api/v1/agents").json()["total"] == 0


def test_agent_rejects_unregistered_provider(client, account):
    response = client.post(
        "/api/v1/agents",
        json={
            "name": "Invalid provider agent",
            "provider_id": "openai",
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 400
    assert "not registered" in response.json()["detail"]


def test_agents_are_isolated_per_user(client, account, register_user):
    client.post(
        "/api/v1/agents",
        json={"name": "Private agent", "provider_id": "mock"},
        headers={"X-CSRF-Token": account.csrf},
    )
    register_user()

    assert client.get("/api/v1/agents").json()["total"] == 0


def test_knowledge_rejects_unregistered_provider(client, account):
    _upload(client, account.csrf)

    response = client.post(
        "/api/v1/knowledge/ask",
        json={
            "question": "Who answers this?",
            "provider_id": "openai",
        },
        headers={"X-CSRF-Token": account.csrf},
    )

    assert response.status_code == 400
    assert "not registered" in response.json()["detail"]
