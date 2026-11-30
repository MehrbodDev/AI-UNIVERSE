"""Administrator API routes."""

from __future__ import annotations


from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, require_admin, require_csrf
from app.db.base import utcnow
from app.db.models import UsageRecord, User
from app.db.session import get_db
from app.schemas.admin import (
    AdminUsageSummary,
    AdminUserListResponse,
    AdminUserPublic,
    AdminUserUpdate,
)


router = APIRouter(prefix="/admin", tags=["Administration"])


def _user_public(user: User) -> AdminUserPublic:
    return AdminUserPublic(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        email_verified=user.email_verified_at is not None,
        created_at=user.created_at,
    )


@router.get("/users", response_model=AdminUserListResponse)
async def list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(
        select(func.count()).select_from(User)
    ) or 0

    result = await db.execute(
        select(User)
        .order_by(User.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    return AdminUserListResponse(
        users=[
            _user_public(user)
            for user in result.scalars().all()
        ],
        total=int(total),
    )


@router.patch("/users/{user_id}", response_model=AdminUserPublic)
async def update_user(
    user_id: str,
    payload: AdminUserUpdate,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    if auth.user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )

    if user_id == auth.user.id and (
        payload.is_active is False
        or payload.role == "user"
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own administrator access.",
        )

    user = await db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    changes = payload.model_dump(exclude_unset=True)

    for field, value in changes.items():
        if value is not None:
            setattr(user, field, value)

    await db.commit()
    await db.refresh(user)

    return _user_public(user)


@router.get("/usage", response_model=AdminUsageSummary)
async def usage_overview(
    _: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    now = utcnow()
    day_start = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )

    users = await db.scalar(
        select(func.count()).select_from(User)
    ) or 0
    total_requests = await db.scalar(
        select(func.count()).select_from(UsageRecord)
    ) or 0
    today_requests = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(UsageRecord.created_at >= day_start)
    ) or 0
    input_tokens = await db.scalar(
        select(func.sum(UsageRecord.input_tokens))
    )
    output_tokens = await db.scalar(
        select(func.sum(UsageRecord.output_tokens))
    )
    cost = await db.scalar(
        select(func.sum(UsageRecord.cost_usd)).where(
            UsageRecord.cost_usd.is_not(None)
        )
    )
    unknown_costs = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(
            UsageRecord.cost_known.is_(False),
            UsageRecord.provider != "mock",
        )
    ) or 0

    return AdminUsageSummary(
        users=int(users),
        requests_total=int(total_requests),
        requests_today=int(today_requests),
        input_tokens_total=int(input_tokens or 0),
        output_tokens_total=int(output_tokens or 0),
        cost_usd_total=float(cost) if cost is not None else None,
        cost_available=cost is not None and not unknown_costs,
    )
