"""Controlled-beta invitation workflow."""

from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import hash_password
from app.auth.sessions import as_utc
from app.auth.tokens import generate_token, hash_token
from app.db.base import utcnow
from app.db.models import Invitation, User, UserPreference
from app.schemas.auth import (
    AcceptInvitationRequest,
    InvitationCreateRequest,
    InvitationPublic,
)
from app.services.accounts import audit


INVITATION_TTL_HOURS = 72


def to_invitation_public(invitation: Invitation) -> InvitationPublic:
    return InvitationPublic(
        id=invitation.id,
        email=invitation.email,
        role=invitation.role,
        created_at=invitation.created_at,
        expires_at=invitation.expires_at,
        used_at=invitation.used_at,
        revoked_at=invitation.revoked_at,
    )


async def create_invitation(
    db: AsyncSession,
    admin: User,
    payload: InvitationCreateRequest,
    request: Request,
) -> tuple[Invitation, str]:
    email = str(payload.email).strip().lower()
    existing = await db.scalar(
        select(User.id).where(User.email == email)
    )

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    await db.execute(
        update(Invitation)
        .where(
            Invitation.email == email,
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )

    raw_token = generate_token()
    now = utcnow()
    invitation = Invitation(
        email=email,
        role=payload.role,
        token_hash=hash_token(raw_token),
        invited_by=admin.id,
        created_at=now,
        expires_at=now + timedelta(hours=INVITATION_TTL_HOURS),
    )

    db.add(invitation)
    audit(
        db,
        admin.id,
        "admin.invitation_created",
        request,
        {"invited_email_domain": email.rsplit("@", 1)[-1]},
    )
    await db.commit()
    await db.refresh(invitation)

    return invitation, raw_token


async def list_invitations(
    db: AsyncSession,
    *,
    limit: int,
    offset: int,
) -> tuple[list[InvitationPublic], int]:
    from sqlalchemy import func

    total = await db.scalar(
        select(func.count()).select_from(Invitation)
    ) or 0

    result = await db.execute(
        select(Invitation)
        .order_by(Invitation.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    return [
        to_invitation_public(invitation)
        for invitation in result.scalars().all()
    ], int(total)


async def revoke_invitation(
    db: AsyncSession,
    invitation_id: str,
    admin: User,
    request: Request,
) -> None:
    invitation = await db.get(Invitation, invitation_id)

    if invitation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found.",
        )

    if invitation.used_at is None and invitation.revoked_at is None:
        invitation.revoked_at = utcnow()

    audit(
        db,
        admin.id,
        "admin.invitation_revoked",
        request,
        {"invitation_id": invitation.id},
    )
    await db.commit()


async def accept_invitation(
    db: AsyncSession,
    payload: AcceptInvitationRequest,
    request: Request,
) -> User:
    result = await db.execute(
        select(Invitation).where(
            Invitation.token_hash == hash_token(payload.token)
        )
    )
    invitation = result.scalar_one_or_none()

    if (
        invitation is None
        or invitation.used_at is not None
        or invitation.revoked_at is not None
        or as_utc(invitation.expires_at) <= utcnow()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation is invalid or has expired.",
        )

    email = invitation.email.strip().lower()
    existing = await db.scalar(
        select(User.id).where(User.email == email)
    )

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        role=invitation.role,
        date_of_birth=payload.date_of_birth,
        email_verified_at=utcnow(),
    )

    db.add(user)
    await db.flush()
    db.add(UserPreference(user_id=user.id))
    invitation.used_at = utcnow()

    audit(db, user.id, "account.invitation_accepted", request)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None

    await db.refresh(user)

    return user
