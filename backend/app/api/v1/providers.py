"""Provider status API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.schemas.providers import ProviderListResponse, ProviderStatus
from app.services.providers import (
    get_provider_status,
    list_provider_statuses,
)


router = APIRouter(prefix="/providers", tags=["Providers"])


@router.get("", response_model=ProviderListResponse)
async def list_providers():
    return list_provider_statuses()


@router.get("/{provider_id}", response_model=ProviderStatus)
async def provider_detail(provider_id: str):
    try:
        return get_provider_status(provider_id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
