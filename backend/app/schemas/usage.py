"""Usage and quota API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ProviderUsageSummary(BaseModel):
    provider: str
    requests: int
    input_tokens: int
    output_tokens: int
    cost_usd: float | None = None


class UsageSummary(BaseModel):
    requests_today: int
    daily_limit: int
    remaining_today: int
    requests_this_month: int
    input_tokens_this_month: int
    output_tokens_this_month: int
    spend_usd: float | None = None
    spend_limit_usd: float | None = None
    spend_remaining_usd: float | None = None
    cost_available: bool = False
    unknown_cost_present: bool = False
    providers: list[ProviderUsageSummary]


class UsageRecordPublic(BaseModel):
    provider: str
    model: str | None
    status: str
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: float | None
    created_at: datetime


class UsageRecordsResponse(BaseModel):
    records: list[UsageRecordPublic]
    total: int
    limit: int
    offset: int
