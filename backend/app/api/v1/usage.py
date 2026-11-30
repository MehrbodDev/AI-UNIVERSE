"""Usage API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth
from app.db.session import get_db
from app.schemas.usage import UsageRecordsResponse, UsageSummary
from app.services import usage


router = APIRouter(prefix="/usage", tags=["Usage"])


@router.get("", response_model=UsageSummary)
async def get_usage(
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    return await usage.usage_summary(db, auth.user)


@router.get("/records", response_model=UsageRecordsResponse)
async def get_usage_records(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    records, total = await usage.usage_records(
        db,
        auth.user,
        limit=limit,
        offset=offset,
    )

    return UsageRecordsResponse(
        records=records,
        total=total,
        limit=limit,
        offset=offset,
    )
