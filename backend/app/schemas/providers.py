"""Rich provider status API schemas."""

from __future__ import annotations

from pydantic import BaseModel


class ProviderStatus(BaseModel):
    id: str
    name: str
    company: str
    catalog_status: str
    lifecycle_status: str
    implemented: bool
    configured: bool
    registered: bool
    available: bool
    enabled: bool
    has_api_key: bool
    mock_tested: bool
    live_verified: bool
    verification_status: str
    model: str | None = None
    reason: str


class ProviderListResponse(BaseModel):
    providers: list[ProviderStatus]
    total: int
    registered: int
    available: int
