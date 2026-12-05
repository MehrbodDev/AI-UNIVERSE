
import asyncio

import pytest
from pydantic import ValidationError

from app.providers.base import BaseProvider
from app.providers.models import (
    ProviderMessage,
    ProviderRequest,
    ProviderResponse,
    sequential_messages,
)


class DummyProvider(BaseProvider):
    provider_name = "dummy"
    model_name = "dummy-v1"

    async def chat(self, message: str) -> str:
        return f"Response: {message}"


def test_provider_request_normalizes_message():
    request = ProviderRequest(message="  Hello AI  ")

    assert request.message == "Hello AI"


def test_provider_request_rejects_empty_message():
    with pytest.raises(ValidationError):
        ProviderRequest(message="   ")


def test_provider_request_rejects_empty_model():
    with pytest.raises(ValidationError):
        ProviderRequest(
            message="Hello",
            model="   ",
        )


def test_provider_request_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        ProviderRequest(
            message="Hello",
            unknown_field="value",
        )


def test_provider_response_contains_standard_fields():
    response = ProviderResponse(
        content="Hello!",
        provider="dummy",
        model="dummy-v1",
    )

    assert response.content == "Hello!"
    assert response.provider == "dummy"
    assert response.model == "dummy-v1"


def test_generate_returns_standardized_response():
    provider = DummyProvider()

    request = ProviderRequest(
        message="Hello AI",
    )

    response = asyncio.run(provider.generate(request))

    assert isinstance(response, ProviderResponse)
    assert response.content == "Response: Hello AI"
    assert response.provider == "dummy"
    assert response.model == "dummy-v1"


def test_generate_uses_requested_model():
    provider = DummyProvider()

    request = ProviderRequest(
        message="Hello AI",
        model="custom-model",
    )

    response = asyncio.run(provider.generate(request))

    assert response.model == "custom-model"


def test_generate_rejects_invalid_request_type():
    provider = DummyProvider()

    with pytest.raises(TypeError):
        asyncio.run(provider.generate("Hello AI"))


def test_provider_request_accepts_normalized_context():
    request = ProviderRequest(
        message="  Current question  ",
        system="  System guidance  ",
        history=[
            ProviderMessage(
                role="user",
                content="  Earlier question  ",
            ),
            ProviderMessage(
                role="assistant",
                content="  Earlier answer  ",
            ),
        ],
        max_output_tokens=512,
    )

    assert request.message == "Current question"
    assert request.system == "System guidance"
    assert request.history[0].content == "Earlier question"
    assert request.max_output_tokens == 512


def test_provider_request_rejects_invalid_context():
    with pytest.raises(ValidationError):
        ProviderRequest(
            message="Hello",
            history=[{"role": "system", "content": "Not allowed"}],
        )

    with pytest.raises(ValidationError):
        ProviderRequest(message="Hello", max_output_tokens=0)


def test_sequential_messages_merges_consecutive_user_turns():
    sequence = sequential_messages(
        [
            ProviderMessage(role="user", content="First"),
            ProviderMessage(role="user", content="Second"),
            ProviderMessage(role="assistant", content="Answer"),
        ],
        "Third",
    )

    assert [(item.role, item.content) for item in sequence] == [
        ("user", "First\n\nSecond"),
        ("assistant", "Answer"),
        ("user", "Third"),
    ]
