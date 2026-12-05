"""Session lifecycle management."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import generate_token, hash_token
from app.config.settings import settings
from app.db.base import utcnow
from app.db.models import AuthSession, User


@dataclass(frozen=True)
class SessionTokens:
    token: str
    csrf_token: str


def as_utc(value: datetime) -> datetime:
    """Normalize SQLite timestamps to timezone-aware UTC values."""

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def session_is_expired(session: AuthSession) -> bool:
    if session.revoked_at is not None:
        return True

    return as_utc(session.expires_at) <= utcnow()


async def create_session(
    db: AsyncSession,
    user: User,
    request: Request,
) -> SessionTokens:
    """Create a revocable server-side session for a user."""

    token = generate_token()
    csrf_token = generate_token()
    now = utcnow()

    client_host = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    session = AuthSession(
        user_id=user.id,
        token_hash=hash_token(token),
        csrf_token_hash=hash_token(csrf_token),
        created_at=now,
        last_seen_at=now,
        expires_at=now
        + timedelta(hours=settings.session_ttl_hours),
        ip_address=client_host[:64] if client_host else None,
        user_agent=user_agent[:512] if user_agent else None,
    )

    db.add(session)
    await db.flush()

    return SessionTokens(token=token, csrf_token=csrf_token)


async def find_session(
    db: AsyncSession,
    token: str,
) -> AuthSession | None:
    if not token:
        return None

    result = await db.execute(
        select(AuthSession).where(
            AuthSession.token_hash == hash_token(token)
        )
    )

    return result.scalar_one_or_none()


async def revoke_session(
    db: AsyncSession,
    session: AuthSession,
) -> None:
    if session.revoked_at is None:
        session.revoked_at = utcnow()


def set_auth_cookies(
    response: Response,
    tokens: SessionTokens,
) -> None:
    max_age = settings.session_ttl_hours * 3600
    common = {
        "max_age": max_age,
        "path": "/",
        "secure": settings.session_cookie_secure,
        "samesite": "lax",
    }

    response.set_cookie(
        key=settings.session_cookie_name,
        value=tokens.token,
        httponly=True,
        **common,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=tokens.csrf_token,
        httponly=False,
        **common,
    )


def clear_auth_cookies(response: Response) -> None:
    common = {
        "path": "/",
        "secure": settings.session_cookie_secure,
        "samesite": "lax",
    }

    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        **common,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        httponly=False,
        **common,
    )
