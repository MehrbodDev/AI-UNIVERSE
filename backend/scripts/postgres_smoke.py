"""PostgreSQL smoke test used by CI against a real service container."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient


def main() -> None:
    email = f"pg-smoke-{uuid.uuid4().hex}@example.com"
    password = "StrongPass123"

    from app.main import app

    with TestClient(app) as client:
        registered = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": password,
                "display_name": "PG Smoke",
                "date_of_birth": "2000-01-01",
                "accept_terms": True,
                "age_attestation": True,
            },
        )
        assert registered.status_code in {201}, registered.text
        token = registered.json().get("verification_token")
        assert token, "EXPOSE_DEV_TOKENS must be true for the smoke test"

        verified = client.post(
            "/api/v1/auth/email/verify",
            json={"token": token},
        )
        assert verified.status_code == 200, verified.text

        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200, login.text

        created = client.post(
            "/api/v1/conversations",
            json={"module": "research", "provider_ids": ["mock"]},
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert created.status_code == 201, created.text
        conversation_id = created.json()["id"]

        message = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={
                "message": "PostgreSQL persistence smoke test",
                "provider_ids": ["mock"],
            },
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert message.status_code == 200, message.text
        assert message.json()["results"][0]["status"] == "success"

        detail = client.get(
            f"/api/v1/conversations/{conversation_id}"
        )
        assert detail.status_code == 200
        assert len(detail.json()["messages"]) == 2

        document = client.post(
            "/api/v1/knowledge/documents",
            files={
                "file": (
                    "pg-notes.txt",
                    b"PostgreSQL persistence notes for AI UNIVERSE.",
                    "text/plain",
                )
            },
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert document.status_code == 200, document.text

        agent = client.post(
            "/api/v1/agents",
            json={
                "name": "PG Smoke Agent",
                "provider_id": "mock",
            },
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert agent.status_code == 201, agent.text

        run = client.post(
            f"/api/v1/agents/{agent.json()['id']}/run",
            json={"task": "Summarize the smoke test."},
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        assert run.status_code == 200, run.text

        usage = client.get("/api/v1/usage")
        assert usage.status_code == 200
        assert usage.json()["requests_today"] >= 2

    print("postgres smoke: ok")


if __name__ == "__main__":
    main()
