"""Agent workspace API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.conversation import ProviderResult


class AgentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    instructions: str = Field(default="", max_length=4000)
    provider_id: str = Field(default="mock", min_length=1, max_length=50)
    enabled: bool = True

    @field_validator("name", "provider_id")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Value cannot be empty.")

        return normalized


class AgentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    instructions: str | None = Field(default=None, max_length=4000)
    provider_id: str | None = Field(default=None, min_length=1, max_length=50)
    enabled: bool | None = None

    @field_validator("name", "provider_id")
    @classmethod
    def normalize_identifier(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()

        if not normalized:
            raise ValueError("Value cannot be empty.")

        return normalized


class AgentPublic(BaseModel):
    id: str
    name: str
    description: str
    instructions: str
    provider_id: str
    enabled: bool
    created_at: datetime
    updated_at: datetime


class AgentListResponse(BaseModel):
    agents: list[AgentPublic]
    total: int


class AgentRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: str = Field(min_length=1, max_length=10000)

    @field_validator("task")
    @classmethod
    def normalize_task(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Task cannot be empty.")

        return normalized


class AgentRunResponse(BaseModel):
    conversation_id: str
    agent: AgentPublic
    result: ProviderResult
