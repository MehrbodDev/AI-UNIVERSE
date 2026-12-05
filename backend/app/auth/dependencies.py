"""FastAPI authentication and authorization dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.sessions import (
    as_utc,
    find_session,
    session_is_expired,
)
from app.auth.tokens import hash_token, tokens_equal
from app.config.settings import settings
from app.db.base import utcnow
from app.db.models import AuthSession, User
from app.db.session import get_db


@dataclass
class AuthContext:
    user: User
    session: AuthSession


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
    )


async def get_current_auth(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthContext:
    token = request.cookies.get(settings.session_cookie_name)

    if not token:
        raise _unauthorized()

    session = await find_session(db, token)

    if session is None or session_is_expired(session):
        raise _unauthorized()

    result = await db.execute(
        select(User).where(User.id == session.user_id)
    )
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise _unauthorized()

    now = utcnow()

    if now - as_utc(session.last_seen_at) > timedelta(minutes=5):
        session.last_seen_at = now
        await db.commit()

    return AuthContext(user=user, session=session)


async def require_csrf(
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
) -> AuthContext:
    """Validate the double-submit CSRF token for state changes."""

    header_token = request.headers.get("x-csrf-token")
    cookie_token = request.cookies.get(settings.csrf_cookie_name)

    if (
        not header_token
        or not cookie_token
        or not tokens_equal(header_token, cookie_token)
        or not tokens_equal(
            hash_token(header_token),
            auth.session.csrf_token_hash,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )

    return auth


async def require_admin(
    auth: AuthContext = Depends(get_current_auth),
) -> AuthContext:
    if auth.user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )

    return auth


def session_expiry_is_valid(session: AuthSession) -> bool:
    return as_utc(session.expires_at) > utcnow()
