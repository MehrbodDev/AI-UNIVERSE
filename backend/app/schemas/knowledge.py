"""Knowledge base API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentPublic(BaseModel):
    id: str
    title: str
    filename: str
    mime_type: str
    size_bytes: int
    created_at: datetime
    content_preview: str = ""


class DocumentListResponse(BaseModel):
    documents: list[DocumentPublic]
    total: int


class KnowledgeAskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    document_ids: list[str] = Field(default_factory=list, max_length=10)
    provider_id: str = Field(default="mock", min_length=1, max_length=50)

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Question cannot be empty.")

        return normalized

    @field_validator("provider_id")
    @classmethod
    def normalize_provider_id(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Provider ID cannot be empty.")

        return normalized


class Citation(BaseModel):
    document_id: str
    title: str
    snippet: str


class KnowledgeAskResponse(BaseModel):
    answer: str
    provider: str
    model: str
    citations: list[Citation]
