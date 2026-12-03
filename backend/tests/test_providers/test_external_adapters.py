from __future__ import annotations

import asyncio
import json

import httpx

from app.config.settings import ProviderSettings
from app.core.http_client import create_http_client
from app.providers.adapters.anthropic_adapter import AnthropicAdapter
from app.providers.adapters.gemini_adapter import GeminiAdapter
from app.providers.adapters.openai_compatible_adapter import (
    OpenAICompatibleAdapter,
)
from app.providers.factory import ProviderFactory
from app.providers.models import ProviderRequest


def test_openai_compatible_adapter_parses_response():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": "compatible reply",
                        }
                    }
                ],
                "usage": {
                    "prompt_tokens": 4,
                    "completion_tokens": 2,
                },
            },
        )

    async def execute():
        client = create_http_client(transport=httpx.MockTransport(handler))
        try:
            adapter = OpenAICompatibleAdapter(
                provider_name="deepseek",
                api_key="test-key",
                base_url="https://api.example.com/v1",
                model_name="test-model",
                http_client=client,
            )
            return await adapter.generate(
                ProviderRequest(message="Hello compatible")
            )
        finally:
            await client.aclose()

    response = asyncio.run(execute())

    assert captured["path"] == "/v1/chat/completions"
    assert captured["auth"] == "Bearer test-key"
    assert captured["body"]["messages"][0]["content"] == "Hello compatible"
    assert response.content == "compatible reply"
    assert response.provider == "deepseek"
    assert response.input_tokens == 4
    assert response.output_tokens == 2


def test_gemini_adapter_parses_response():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["key"] = request.headers.get("x-goog-api-key")
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "gemini reply"}]
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 3,
                    "candidatesTokenCount": 5,
                },
            },
        )

    async def execute():
        client = create_http_client(transport=httpx.MockTransport(handler))
        try:
            adapter = GeminiAdapter(
                api_key="gemini-key",
                model_name="gemini-test",
                base_url="https://generativelanguage.googleapis.com/v1beta",
                http_client=client,
            )
            return await adapter.generate(
                ProviderRequest(message="Hello Gemini")
            )
        finally:
            await client.aclose()

    response = asyncio.run(execute())

    assert captured["path"].endswith(
        "/models/gemini-test:generateContent"
    )
    assert captured["key"] == "gemini-key"
    assert response.content == "gemini reply"
    assert response.provider == "gemini"
    assert response.input_tokens == 3
    assert response.output_tokens == 5


def test_anthropic_adapter_parses_response():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["key"] = request.headers.get("x-api-key")
        captured["version"] = request.headers.get("anthropic-version")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "content": [
                    {"type": "text", "text": "claude reply"},
                ],
                "usage": {
                    "input_tokens": 7,
                    "output_tokens": 9,
                },
            },
        )

    async def execute():
        client = create_http_client(transport=httpx.MockTransport(handler))
        try:
            adapter = AnthropicAdapter(
                api_key="claude-key",
                model_name="claude-test",
                base_url="https://api.anthropic.com/v1",
                http_client=client,
            )
            return await adapter.generate(
                ProviderRequest(message="Hello Claude")
            )
        finally:
            await client.aclose()

    response = asyncio.run(execute())

    assert captured["path"] == "/v1/messages"
    assert captured["key"] == "claude-key"
    assert captured["version"] == "2023-06-01"
    assert captured["body"]["messages"][0]["content"] == "Hello Claude"
    assert response.content == "claude reply"
    assert response.provider == "claude"
    assert response.input_tokens == 7
    assert response.output_tokens == 9


def test_factory_creates_all_implemented_external_providers():
    provider_ids = [
        "openai",
        "gemini",
        "claude",
        "deepseek",
        "grok",
        "qwen",
        "kimi",
        "mistral",
        "glm",
        "perplexity",
    ]
    settings = ProviderSettings(
        enabled=True,
        api_key="test-key",
    )

    async def execute():
        client = create_http_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json={})
            )
        )
        try:
            providers = [
                ProviderFactory.create_provider(
                    provider_id,
                    settings,
                    http_client=client,
                )
                for provider_id in provider_ids
            ]
        finally:
            await client.aclose()

        return providers

    providers = asyncio.run(execute())

    assert [provider.provider_name for provider in providers] == provider_ids
    assert all(provider.model_name for provider in providers)
