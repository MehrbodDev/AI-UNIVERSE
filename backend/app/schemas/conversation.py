"""Conversation, message, and orchestration API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

WorkspaceModule = Literal[
    "chat",
    "arena",
    "research",
    "classroom",
    "code",
    "creative",
    "agents",
    "knowledge",
]


def _normalize_provider_ids(values: list[str]) -> list[str]:
    normalized: list[str] = []

    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Provider IDs must be non-empty strings.")

        candidate = value.strip()

        if candidate != value:
            raise ValueError(
                "Provider IDs cannot contain surrounding whitespace."
            )

        if candidate in normalized:
            raise ValueError("Duplicate providers are not allowed.")

        normalized.append(candidate)

    return normalized


class ConversationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=200)
    module: WorkspaceModule = "chat"
    provider_ids: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    @field_validator("provider_ids")
    @classmethod
    def validate_providers(cls, value: list[str]) -> list[str]:
        return _normalize_provider_ids(value)


class ConversationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    provider_ids: list[str] | None = Field(default=None, max_length=5)
    archived: bool | None = None

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    @field_validator("provider_ids")
    @classmethod
    def validate_providers(
        cls,
        value: list[str] | None,
    ) -> list[str] | None:
        if value is None:
            return None

        return _normalize_provider_ids(value)


class ConversationSummary(BaseModel):
    id: str
    title: str
    module: WorkspaceModule
    provider_ids: list[str]
    archived: bool
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class MessagePublic(BaseModel):
    id: str
    role: Literal["user", "assistant", "system"]
    content: str
    provider: str | None = None
    model: str | None = None
    status: Literal["success", "error", "pending"]
    error_code: str | None = None
    error_message: str | None = None
    duration_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    request_group: str | None = None
    retry_of: str | None = None
    created_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[MessagePublic]


class ConversationListResponse(BaseModel):
    conversations: list[ConversationSummary]
    total: int
    limit: int
    offset: int


class ProviderUsagePublic(BaseModel):
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    cost_available: bool = False


class ResultError(BaseModel):
    code: str
    message: str
    retryable: bool = False
    retry_after: float | None = None


class ProviderResult(BaseModel):
    provider: str
    model: str | None = None
    status: Literal["success", "error"]
    reply: str | None = None
    error: ResultError | None = None
    duration_ms: int = 0
    usage: ProviderUsagePublic | None = None


class SendMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=10000)
    provider_ids: list[str] = Field(min_length=1, max_length=5)
    model: str | None = Field(default=None, max_length=120)

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Message cannot be empty.")

        return normalized

    @field_validator("provider_ids")
    @classmethod
    def validate_providers(cls, value: list[str]) -> list[str]:
        return _normalize_provider_ids(value)

    @field_validator("model")
    @classmethod
    def normalize_model(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None


class RetryMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_ids: list[str] | None = Field(default=None, max_length=5)
    model: str | None = Field(default=None, max_length=120)

    @field_validator("provider_ids")
    @classmethod
    def validate_providers(
        cls,
        value: list[str] | None,
    ) -> list[str] | None:
        if value is None:
            return None

        return _normalize_provider_ids(value)

    @field_validator("model")
    @classmethod
    def normalize_model(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None


class SendMessageResponse(BaseModel):
    user_message: MessagePublic
    request_group: str
    results: list[ProviderResult]
    conversation: ConversationSummary


class RetryMessageResponse(BaseModel):
    results: list[ProviderResult]
