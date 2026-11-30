"""Usage accounting, quotas, and rate limiting."""

from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.db.base import utcnow
from app.db.models import UsageRecord, User
from app.schemas.conversation import ProviderResult
from app.schemas.usage import (
    ProviderUsageSummary,
    UsageRecordPublic,
    UsageSummary,
)


def _rate_limited(detail: str, retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=detail,
        headers={"Retry-After": str(retry_after)},
    )


async def ensure_quota(
    db: AsyncSession,
    user: User,
    requested: int = 1,
) -> None:
    """Reject a request before any provider call is made."""

    now = utcnow()
    minute_ago = now - timedelta(minutes=1)
    day_start = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    month_start = now.replace(
        day=1,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )

    minute_count = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= minute_ago,
        )
    )

    if (
        settings.rate_limit_per_minute > 0
        and (minute_count or 0) + requested
        > settings.rate_limit_per_minute
    ):
        raise _rate_limited(
            "Request rate limit exceeded. Please wait and try again.",
            retry_after=60,
        )

    day_count = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= day_start,
        )
    )

    if (
        settings.daily_request_quota > 0
        and (day_count or 0) + requested
        > settings.daily_request_quota
    ):
        seconds_until_reset = int(
            (day_start + timedelta(days=1) - now).total_seconds()
        )

        raise _rate_limited(
            "Daily request quota reached.",
            retry_after=max(1, seconds_until_reset),
        )

    if settings.monthly_spend_limit_usd is not None:
        month_spend = await db.scalar(
            select(func.sum(UsageRecord.cost_usd)).where(
                UsageRecord.user_id == user.id,
                UsageRecord.created_at >= month_start,
                UsageRecord.cost_usd.is_not(None),
            )
        )

        if (
            month_spend is not None
            and float(month_spend)
            >= settings.monthly_spend_limit_usd
        ):
            raise _rate_limited(
                "Monthly spending limit reached.",
                retry_after=86400,
            )


def add_usage(
    db: AsyncSession,
    user_id: str,
    conversation_id: str | None,
    result: ProviderResult,
) -> None:
    usage = result.usage

    db.add(
        UsageRecord(
            user_id=user_id,
            conversation_id=conversation_id,
            provider=result.provider,
            model=result.model,
            status=result.status,
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            cost_usd=usage.cost_usd if usage else None,
        )
    )


async def usage_summary(
    db: AsyncSession,
    user: User,
) -> UsageSummary:
    now = utcnow()
    day_start = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    month_start = now.replace(
        day=1,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )

    day_count = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= day_start,
        )
    ) or 0

    month_count = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= month_start,
        )
    ) or 0

    month_input = await db.scalar(
        select(func.sum(UsageRecord.input_tokens)).where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= month_start,
        )
    )
    month_output = await db.scalar(
        select(func.sum(UsageRecord.output_tokens)).where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= month_start,
        )
    )
    month_cost = await db.scalar(
        select(func.sum(UsageRecord.cost_usd)).where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= month_start,
            UsageRecord.cost_usd.is_not(None),
        )
    )

    provider_rows = (
        await db.execute(
            select(
                UsageRecord.provider,
                func.count().label("requests"),
                func.sum(UsageRecord.input_tokens).label("input_tokens"),
                func.sum(UsageRecord.output_tokens).label("output_tokens"),
                func.sum(UsageRecord.cost_usd).label("cost_usd"),
            )
            .where(
                UsageRecord.user_id == user.id,
                UsageRecord.created_at >= month_start,
            )
            .group_by(UsageRecord.provider)
            .order_by(UsageRecord.provider)
        )
    ).all()

    providers = [
        ProviderUsageSummary(
            provider=row.provider,
            requests=int(row.requests or 0),
            input_tokens=int(row.input_tokens or 0),
            output_tokens=int(row.output_tokens or 0),
            cost_usd=(
                float(row.cost_usd)
                if row.cost_usd is not None
                else None
            ),
        )
        for row in provider_rows
    ]

    spend = float(month_cost) if month_cost is not None else None
    limit = settings.monthly_spend_limit_usd

    return UsageSummary(
        requests_today=int(day_count),
        daily_limit=settings.daily_request_quota,
        remaining_today=max(
            0,
            settings.daily_request_quota - int(day_count),
        )
        if settings.daily_request_quota > 0
        else 0,
        requests_this_month=int(month_count),
        input_tokens_this_month=int(month_input or 0),
        output_tokens_this_month=int(month_output or 0),
        spend_usd=spend,
        spend_limit_usd=limit,
        spend_remaining_usd=(
            max(0.0, limit - spend)
            if limit is not None and spend is not None
            else None
        ),
        cost_available=spend is not None,
        providers=providers,
    )


async def usage_records(
    db: AsyncSession,
    user: User,
    *,
    limit: int,
    offset: int,
) -> tuple[list[UsageRecordPublic], int]:
    total = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(UsageRecord.user_id == user.id)
    ) or 0

    result = await db.execute(
        select(UsageRecord)
        .where(UsageRecord.user_id == user.id)
        .order_by(UsageRecord.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    records = [
        UsageRecordPublic(
            provider=record.provider,
            model=record.model,
            status=record.status,
            input_tokens=record.input_tokens,
            output_tokens=record.output_tokens,
            cost_usd=record.cost_usd,
            created_at=record.created_at,
        )
        for record in result.scalars().all()
    ]

    return records, int(total)
