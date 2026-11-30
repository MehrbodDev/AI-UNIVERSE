"""Account settings, sessions, privacy, and deletion routes."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import (
    AuthContext,
    get_current_auth,
    require_csrf,
)
from app.auth.sessions import (
    as_utc,
    clear_auth_cookies,
    revoke_session,
)
from app.db.base import utcnow
from app.db.models import AuthSession, UserPreference
from app.db.session import get_db
from app.schemas.auth import (
    AccountDeleteRequest,
    ChangePasswordRequest,
    PreferencesPublic,
    PreferencesUpdateRequest,
    ProfileUpdateRequest,
    SessionPublic,
    UserPublic,
)
from app.services import accounts


router = APIRouter(prefix="/account", tags=["Account"])


def _preferences_public(preference: UserPreference) -> PreferencesPublic:
    return PreferencesPublic(
        theme=preference.theme,
        language=preference.language,
        store_history=preference.store_history,
        retention_days=preference.retention_days,
        reduce_motion=preference.reduce_motion,
    )


async def _get_preferences(
    db: AsyncSession,
    user_id: str,
) -> UserPreference:
    preference = await db.get(UserPreference, user_id)

    if preference is None:
        preference = UserPreference(user_id=user_id)
        db.add(preference)
        await db.flush()

    return preference


@router.get("", response_model=UserPublic)
async def get_account(
    auth: AuthContext = Depends(get_current_auth),
):
    return accounts.serialize_user(auth.user)


@router.patch("", response_model=UserPublic)
async def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    auth.user.display_name = payload.display_name
    accounts.audit(db, auth.user.id, "account.profile_updated", request)
    await db.commit()
    await db.refresh(auth.user)

    return accounts.serialize_user(auth.user)


@router.post("/password")
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    await accounts.change_password(
        db,
        auth.user,
        payload.current_password,
        payload.new_password,
        auth.session.id,
        request,
    )

    return {"status": "password_changed"}


@router.get("/preferences", response_model=PreferencesPublic)
async def get_preferences(
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    return _preferences_public(
        await _get_preferences(db, auth.user.id)
    )


@router.patch("/preferences", response_model=PreferencesPublic)
async def update_preferences(
    payload: PreferencesUpdateRequest,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    preference = await _get_preferences(db, auth.user.id)
    changes = payload.model_dump(exclude_unset=True)

    for field, value in changes.items():
        if value is not None:
            setattr(preference, field, value)

    await db.commit()
    await db.refresh(preference)

    return _preferences_public(preference)


@router.get("/sessions", response_model=list[SessionPublic])
async def list_sessions(
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AuthSession)
        .where(
            AuthSession.user_id == auth.user.id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > utcnow(),
        )
        .order_by(AuthSession.created_at.desc())
    )

    return [
        SessionPublic(
            id=session.id,
            created_at=as_utc(session.created_at),
            last_seen_at=as_utc(session.last_seen_at),
            expires_at=as_utc(session.expires_at),
            ip_address=session.ip_address,
            user_agent=session.user_agent,
            current=session.id == auth.session.id,
        )
        for session in result.scalars().all()
    ]


@router.delete("/sessions/{session_id}")
async def revoke_one_session(
    session_id: str,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AuthSession).where(
            AuthSession.id == session_id,
            AuthSession.user_id == auth.user.id,
        )
    )
    session = result.scalar_one_or_none()

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        )

    await revoke_session(db, session)
    accounts.audit(db, auth.user.id, "account.session_revoked", request)
    await db.commit()

    return {"status": "revoked"}


@router.post("/sessions/revoke-others")
async def revoke_other_sessions(
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AuthSession).where(
            AuthSession.user_id == auth.user.id,
            AuthSession.id != auth.session.id,
            AuthSession.revoked_at.is_(None),
        )
    )

    revoked = 0

    for session in result.scalars().all():
        await revoke_session(db, session)
        revoked += 1

    accounts.audit(
        db,
        auth.user.id,
        "account.other_sessions_revoked",
        request,
        {"count": revoked},
    )
    await db.commit()

    return {"status": "revoked", "count": revoked}


@router.get("/export")
async def export_data(
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    payload = await accounts.export_user_data(db, auth.user)

    return Response(
        content=json.dumps(payload, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": (
                'attachment; filename="ai-universe-export.json"'
            )
        },
    )


@router.delete("")
async def delete_account(
    payload: AccountDeleteRequest,
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    await accounts.delete_account(
        db,
        auth.user,
        payload.password,
        request,
    )

    clear_auth_cookies(response)

    return {"status": "deleted"}
