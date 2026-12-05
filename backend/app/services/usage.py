"""Usage accounting, quotas, spend reservations, and rate limiting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.throttle import Throttle
from app.db.base import utcnow
from app.db.models import (
    UsageBudget,
    UsageRecord,
    UsageReservation,
    User,
)
from app.providers.registry import registry
from app.schemas.conversation import ProviderResult
from app.schemas.usage import (
    ProviderUsageSummary,
    UsageRecordPublic,
    UsageSummary,
)


@dataclass(frozen=True)
class SpendReservationHandle:
    reservation_id: str
    amount_usd: float


def _rate_limited(detail: str, retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=detail,
        headers={"Retry-After": str(max(1, retry_after))},
    )


def _budget_period(now: datetime) -> str:
    return now.strftime("%Y-%m")


async def ensure_quota(
    db: AsyncSession,
    user: User,
    requested: int = 1,
    *,
    throttle: Throttle | None = None,
) -> None:
    """Reject a request before any provider call is made."""

    now = utcnow()

    if throttle is not None:
        if settings.rate_limit_per_minute > 0:
            allowed = await throttle.consume_amount(
                f"quota-minute:{user.id}",
                limit=settings.rate_limit_per_minute,
                window_seconds=60,
                amount=requested,
            )

            if not allowed:
                raise _rate_limited(
                    "Request rate limit exceeded. Please wait and try again.",
                    retry_after=60,
                )

        if settings.daily_request_quota > 0:
            day_start = now.replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            )
            seconds_until_reset = int(
                (day_start + timedelta(days=1) - now).total_seconds()
            )
            allowed = await throttle.consume_amount(
                f"quota-day:{user.id}:{now.date().isoformat()}",
                limit=settings.daily_request_quota,
                window_seconds=max(1, seconds_until_reset),
                amount=requested,
            )

            if not allowed:
                raise _rate_limited(
                    "Daily request quota reached.",
                    retry_after=max(1, seconds_until_reset),
                )

        return

    minute_ago = now - timedelta(minutes=1)
    day_start = now.replace(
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


async def _get_budget(
    db: AsyncSession,
    user: User,
    period: str,
) -> UsageBudget | None:
    result = await db.execute(
        select(UsageBudget)
        .where(
            UsageBudget.user_id == user.id,
            UsageBudget.period == period,
        )
        .with_for_update()
    )

    return result.scalar_one_or_none()


async def _lock_budget(
    db: AsyncSession,
    budget: UsageBudget,
) -> None:
    """Touch the budget row so SQLite serializes the reservation transaction."""

    await db.execute(
        update(UsageBudget)
        .where(UsageBudget.id == budget.id)
        .values(updated_at=utcnow())
    )


async def reserve_spend(
    db: AsyncSession,
    user: User,
    provider_ids: list[str],
    *,
    model: str | None = None,
) -> SpendReservationHandle | None:
    """Atomically reserve a conservative per-provider budget amount.

    A configured spend limit is only enforceable when every external provider
    has an explicit ``reserve_usd`` in ``PROVIDER_PRICING_JSON``. Without that
    metadata, requests are rejected instead of silently bypassing the limit.
    """

    limit = settings.monthly_spend_limit_usd

    if limit is None:
        return None

    now = utcnow()
    period = _budget_period(now)
    month_start = now.replace(
        day=1,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )

    unknown_records = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= month_start,
            UsageRecord.cost_known.is_(False),
            UsageRecord.provider != "mock",
        )
    ) or 0

    if unknown_records:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Spending limit cannot be enforced because previous "
                "external provider costs are unknown. Review the usage "
                "records or raise/remove the limit."
            ),
        )

    budget = await _get_budget(db, user, period)

    if budget is None:
        budget = UsageBudget(
            user_id=user.id,
            period=period,
            settled_usd=0.0,
            unknown_cost=False,
        )
        db.add(budget)

        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            budget = await _get_budget(db, user, period)

            if budget is None:
                raise RuntimeError(
                    "Unable to initialize the usage budget."
                ) from None

    await _lock_budget(db, budget)
    await db.refresh(budget)

    expired_result = await db.execute(
        select(UsageReservation).where(
            UsageReservation.user_id == user.id,
            UsageReservation.status == "reserved",
            UsageReservation.expires_at < now,
        )
    )

    expired_reservations = expired_result.scalars().all()

    for expired in expired_reservations:
        # A crashed/cancelled request may already have incurred external cost.
        # Conservatively charge the reservation and mark the month unaccounted.
        budget.settled_usd += expired.amount_usd
        budget.unknown_cost = True
        expired.status = "expired"

    if expired_reservations:
        # Persist the conservative accounting before the fail-closed check
        # below. Otherwise the rollback triggered by the raised HTTPException
        # would leave the reservations "reserved", so every later request would
        # repeat this path and charge them again.
        #
        # This commits the caller's whole session. Every current caller invokes
        # reserve_spend before adding unrelated rows; keep that invariant.
        await db.commit()
        await db.refresh(budget)

    reserved = await db.scalar(
        select(func.coalesce(func.sum(UsageReservation.amount_usd), 0.0))
        .where(
            UsageReservation.user_id == user.id,
            UsageReservation.status == "reserved",
        )
    )
    reserved = float(reserved or 0.0)

    if budget.unknown_cost:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Spending limit cannot be enforced because previous "
                "external provider costs are unknown. Review the usage "
                "records or raise/remove the limit."
            ),
        )

    reservation_total = 0.0

    for provider_id in provider_ids:
        if provider_id == "mock":
            continue

        try:
            provider = registry.get(provider_id)
        except ValueError:
            # An unregistered provider cannot incur an external cost.
            continue

        if provider.provider_name == "mock":
            continue

        model_name = model or provider.model_name
        pricing = settings.provider_pricing.get(model_name)

        if pricing is None:
            pricing = settings.provider_pricing.get(model_name.lower())

        reserve = pricing.get("reserve_usd") if pricing else None

        if reserve is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Spending limit cannot be enforced because pricing or "
                    f"reserve_usd is missing for model '{model_name}'. "
                    "Configure PROVIDER_PRICING_JSON before allowing "
                    "external provider requests."
                ),
            )

        reservation_total += float(reserve)

    if budget.settled_usd + reserved + reservation_total > limit:
        raise _rate_limited(
            "Monthly spending limit would be exceeded.",
            retry_after=86400,
        )

    if reservation_total <= 0:
        return None

    reservation = UsageReservation(
        user_id=user.id,
        amount_usd=reservation_total,
        status="reserved",
        created_at=now,
        expires_at=now
        + timedelta(seconds=settings.spend_reservation_ttl_seconds),
    )
    db.add(reservation)
    await db.commit()

    return SpendReservationHandle(
        reservation_id=reservation.id,
        amount_usd=reservation_total,
    )


def _result_cost(result: ProviderResult) -> float | None:
    if result.provider == "mock":
        return 0.0

    if result.error is not None and result.error.code in {
        "provider_not_registered",
        "provider_authentication_failed",
        "provider_rate_limit",
        "provider_connection_failed",
    }:
        # These failures occur before a billable provider response.
        return 0.0

    if result.usage is None or not result.usage.cost_available:
        # A timeout or malformed response may still have incurred cost.
        return None

    return result.usage.cost_usd


def add_usage(
    db: AsyncSession,
    user_id: str,
    conversation_id: str | None,
    result: ProviderResult,
) -> None:
    usage = result.usage
    cost = _result_cost(result)

    db.add(
        UsageRecord(
            user_id=user_id,
            conversation_id=conversation_id,
            provider=result.provider,
            model=result.model,
            status=result.status,
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            cost_usd=cost,
            cost_known=cost is not None,
        )
    )


async def settle_spend(
    db: AsyncSession,
    user: User,
    reservation: SpendReservationHandle | None,
    results: list[ProviderResult],
    *,
    conversation_id: str | None = None,
) -> None:
    """Settle a reservation and record per-provider usage."""

    for result in results:
        add_usage(db, user.id, conversation_id, result)

    if reservation is None:
        return

    now = utcnow()
    period = _budget_period(now)
    budget = await _get_budget(db, user, period)

    if budget is None:
        return

    await _lock_budget(db, budget)
    await db.refresh(budget)

    stored = await db.get(
        UsageReservation,
        reservation.reservation_id,
        with_for_update=True,
    )

    if stored is None:
        return

    if stored.status in {"settled", "expired", "released"}:
        if stored.status != "settled":
            stored.status = "settled"
        return

    costs = [_result_cost(result) for result in results]
    all_known = all(cost is not None for cost in costs)

    if all_known:
        budget.settled_usd += sum(cost or 0.0 for cost in costs)
    else:
        # Unknown costs are never treated as zero. Consume the full
        # conservative reservation and flag the month as unaccounted.
        budget.settled_usd += reservation.amount_usd
        budget.unknown_cost = True

    stored.status = "settled"
    budget.updated_at = now


async def release_spend(
    db: AsyncSession,
    user: User,
    reservation: SpendReservationHandle | None,
) -> None:
    if reservation is None:
        return

    now = utcnow()
    period = _budget_period(now)
    budget = await _get_budget(db, user, period)
    stored = await db.get(UsageReservation, reservation.reservation_id)

    if stored is None or stored.status != "reserved":
        return

    if budget is not None:
        await _lock_budget(db, budget)
        await db.refresh(budget)
        budget.settled_usd += reservation.amount_usd
        budget.unknown_cost = True
        budget.updated_at = now

    stored.status = "expired"
    await db.commit()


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
            UsageRecord.cost_known.is_(True),
        )
    )

    unknown_count = await db.scalar(
        select(func.count())
        .select_from(UsageRecord)
        .where(
            UsageRecord.user_id == user.id,
            UsageRecord.created_at >= month_start,
            UsageRecord.cost_known.is_(False),
            UsageRecord.provider != "mock",
        )
    ) or 0

    budget = await db.scalar(
        select(UsageBudget).where(
            UsageBudget.user_id == user.id,
            UsageBudget.period == _budget_period(now),
        )
    )

    unknown_present = bool(unknown_count) or bool(
        budget and budget.unknown_cost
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

    spend = (
        float(month_cost)
        if month_cost is not None and not unknown_present
        else None
    )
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
        cost_available=not unknown_present,
        unknown_cost_present=unknown_present,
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
