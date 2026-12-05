"""Administrator API routes."""

from __future__ import annotations


from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, require_admin, require_csrf
from app.config.settings import settings
from app.db.base import utcnow
from app.db.models import AuthSession, UsageRecord, User
from app.db.session import get_db
from app.schemas.admin import (
    AdminUsageSummary,
    AdminUserListResponse,
    AdminUserPublic,
    AdminUserUpdate,
)
from app.schemas.auth import (
    InvitationCreateRequest,
    InvitationCreatedResponse,
    InvitationListResponse,
)
from app.services import accounts, invitations
from app.services.email import (
    EmailDeliveryError,
    EmailSender,
    get_email_sender,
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


async def _lock_admin_membership(db: AsyncSession) -> list[User]:
    """Lock the administrator set while membership changes are evaluated.

    Precondition: call this before staging any writes in ``db``. SQLite cannot
    start an IMMEDIATE transaction while the session's transaction is still
    open, so this helper commits whatever is pending before taking the write
    lock. ``update_user`` calls it before mutating the target, which keeps that
    commit a no-op for the only current caller.

    PostgreSQL row-locks every current administrator. SQLite ignores
    ``FOR UPDATE``, so an IMMEDIATE transaction takes its database-wide write
    lock before any administrator state is read.
    """

    is_sqlite = db.get_bind().dialect.name == "sqlite"

    if is_sqlite:
        # Precondition: no route-level writes are staged yet, so this ends the
        # implicit read transaction without persisting unrelated state.
        await db.commit()
        await db.execute(text("BEGIN IMMEDIATE"))

    statement = select(User).where(User.role == "admin").order_by(User.id)

    if not is_sqlite:
        statement = statement.with_for_update()

    result = await db.execute(statement)
    return list(result.scalars().all())


@router.patch("/users/{user_id}", response_model=AdminUserPublic)
async def update_user(
    user_id: str,
    payload: AdminUserUpdate,
    request: Request,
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

    admin_members = await _lock_admin_membership(db)

    user = await db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    await db.refresh(user)

    changes = payload.model_dump(exclude_unset=True)
    next_role = changes.get("role") or user.role
    next_active = changes.get("is_active")

    if next_active is None:
        next_active = user.is_active

    if user.role == "admin" and user.is_active and (
        next_role != "admin" or next_active is False
    ):
        active_admins = sum(
            1 for admin in admin_members if admin.is_active
        )

        if active_admins <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one active administrator is required.",
            )

    was_admin = user.role == "admin"
    was_active = user.is_active

    for field, value in changes.items():
        if value is not None:
            setattr(user, field, value)

    loses_admin = was_admin and next_role != "admin"
    deactivated = was_active and next_active is False

    if loses_admin or deactivated:
        await db.execute(
            update(AuthSession)
            .where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=utcnow())
        )

    accounts.audit(
        db,
        auth.user.id,
        "admin.user_updated",
        request,
        {
            "target_user_id": user.id,
            "changes": changes,
        },
    )
    await db.commit()
    await db.refresh(user)

    return _user_public(user)


def _require_admin(auth: AuthContext) -> None:
    if auth.user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )


@router.get("/invitations", response_model=InvitationListResponse)
async def list_invitations(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    items, total = await invitations.list_invitations(
        db,
        limit=limit,
        offset=offset,
    )

    return InvitationListResponse(invitations=items, total=total)


@router.post(
    "/invitations",
    response_model=InvitationCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_invitation(
    payload: InvitationCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    email_sender: EmailSender = Depends(get_email_sender),
    db: AsyncSession = Depends(get_db),
):
    _require_admin(auth)

    invitation, raw_token = await invitations.create_invitation(
        db,
        auth.user,
        payload,
        request,
    )

    if email_sender.configured:
        try:
            await email_sender.send(
                invitation.email,
                "You are invited to AI UNIVERSE",
                (
                    "You have been invited to AI UNIVERSE.\n\n"
                    f"Invitation token:\n{raw_token}\n\n"
                    f"Accept it at {settings.app_base_url.rstrip('/')}"
                    "/invite\n\nThe invitation expires in 72 hours."
                ),
            )
        except EmailDeliveryError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Invitation was created, but email delivery failed. "
                    "Retry or revoke and recreate the invitation."
                ),
            ) from error

    return InvitationCreatedResponse(
        **invitations.to_invitation_public(invitation).model_dump(),
        dev_token=raw_token if settings.expose_dev_tokens else None,
    )


@router.delete("/invitations/{invitation_id}")
async def revoke_invitation(
    invitation_id: str,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    _require_admin(auth)
    await invitations.revoke_invitation(
        db,
        invitation_id,
        auth.user,
        request,
    )

    return {"status": "revoked"}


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
