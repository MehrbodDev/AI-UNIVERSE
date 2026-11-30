"""Administrator API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AdminUserPublic(BaseModel):
    id: str
    email: str
    display_name: str | None
    role: str
    is_active: bool
    email_verified: bool
    created_at: datetime


class AdminUserListResponse(BaseModel):
    users: list[AdminUserPublic]
    total: int


class AdminUserUpdate(BaseModel):
    role: str | None = Field(default=None, pattern="^(user|admin)$")
    is_active: bool | None = None


class AdminUsageSummary(BaseModel):
    users: int
    requests_total: int
    requests_today: int
    input_tokens_total: int
    output_tokens_total: int
    cost_usd_total: float | None
    cost_available: bool
