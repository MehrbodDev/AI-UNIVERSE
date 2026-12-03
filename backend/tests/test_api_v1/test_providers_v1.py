from fastapi.testclient import TestClient

from app.config.settings import ProviderSettings
from app.main import app
from app.providers.registry import registry


def test_provider_status_separates_catalog_and_runtime():
    with TestClient(app) as client:
        payload = client.get("/api/v1/providers").json()

    mock = next(
        provider
        for provider in payload["providers"]
        if provider["id"] == "mock"
    )
    openai = next(
        provider
        for provider in payload["providers"]
        if provider["id"] == "openai"
    )

    assert mock["registered"] is True
    assert mock["available"] is True
    assert openai["catalog_status"] == "planned"
    assert openai["registered"] is False
    assert openai["available"] is False


def test_openai_registers_only_when_configured(monkeypatch):
    monkeypatch.setitem(
        registry._provider_configs,
        "openai",
        ProviderSettings(
            enabled=True,
            api_key="test-key-not-real",
            default_model="test-model",
        ),
    )

    with TestClient(app) as client:
        payload = client.get("/api/v1/providers").json()

    openai = next(
        provider
        for provider in payload["providers"]
        if provider["id"] == "openai"
    )

    assert openai["registered"] is True
    assert openai["available"] is True
    assert openai["has_api_key"] is True
    assert openai["model"] == "test-model"


def test_gemini_registers_when_configured(monkeypatch):
    monkeypatch.setitem(
        registry._provider_configs,
        "gemini",
        ProviderSettings(
            enabled=True,
            api_key="test-key-not-real",
            default_model="gemini-test",
        ),
    )

    with TestClient(app) as client:
        payload = client.get("/api/v1/providers").json()

    gemini = next(
        provider
        for provider in payload["providers"]
        if provider["id"] == "gemini"
    )

    assert gemini["registered"] is True
    assert gemini["available"] is True
    assert gemini["model"] == "gemini-test"
