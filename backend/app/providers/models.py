from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


ProviderMessageRole = Literal["user", "assistant"]


class ProviderMessage(BaseModel):
    """One normalized conversation message supplied to a provider."""

    model_config = ConfigDict(extra="forbid")

    role: ProviderMessageRole
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Message content cannot be empty.")

        return normalized


def sequential_messages(
    history: list[ProviderMessage],
    message: str,
) -> list[ProviderMessage]:
    """
    Return history plus the current user message as valid role alternation.

    Consecutive messages with the same role are merged. This can happen when
    a provider failed on an earlier turn and therefore has no assistant reply
    for that turn. Anthropic and Gemini require alternating roles.
    """

    sequence = [*history, ProviderMessage(role="user", content=message)]
    normalized: list[ProviderMessage] = []

    for item in sequence:
        if normalized and normalized[-1].role == item.role:
            combined = (
                normalized[-1].content.rstrip()
                + "\n\n"
                + item.content.lstrip()
            ).strip()

            normalized[-1] = ProviderMessage(
                role=item.role,
                content=combined,
            )
            continue

        normalized.append(item)

    return normalized


class ProviderRequest(BaseModel):
    """Standard request sent to an AI provider."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1)
    model: str | None = None
    system: str | None = None
    history: list[ProviderMessage] = Field(
        default_factory=list,
        max_length=100,
    )
    max_output_tokens: int | None = Field(
        default=None,
        ge=1,
        le=32768,
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Message cannot be empty.")

        return value

    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError("Model name cannot be empty.")

        return value

    @field_validator("system")
    @classmethod
    def validate_system(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()

        return normalized or None


class ProviderResponse(BaseModel):
    """Standard response returned by an AI provider."""

    model_config = ConfigDict(extra="forbid")

    content: str
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)
