"""Account lifecycle services."""

from __future__ import annotations

import os
from datetime import date, timedelta
from typing import cast

from fastapi import HTTPException, Request, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import (
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.auth.eligibility import require_adult
from app.auth.sessions import as_utc, revoke_session
from app.auth.tokens import generate_token, hash_token
from app.config.settings import settings
from app.db.base import utcnow
from app.db.models import (
    Agent,
    AuditEvent,
    AuthSession,
    Conversation,
    EmailToken,
    KnowledgeDocument,
    Message,
    UsageRecord,
    User,
    UserPreference,
)
from app.db.session import SessionLocal
from app.schemas.auth import RegisterRequest, UserPublic


_DUMMY_PASSWORD_HASH = hash_password("PlaceholderPassword1")
EMAIL_TOKEN_TTL_HOURS = 24
PASSWORD_RESET_TTL_HOURS = 1


def _conflict(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=detail,
    )


def parse_bootstrap_date(value: str) -> date:
    """Validate the bootstrap administrator's date of birth."""

    try:
        date_of_birth = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(
            "BOOTSTRAP_ADMIN_DATE_OF_BIRTH must be a valid ISO date."
        ) from None

    if date_of_birth > date.today():
        raise ValueError(
            "BOOTSTRAP_ADMIN_DATE_OF_BIRTH cannot be in the future."
        )

    require_adult(date_of_birth)

    return date_of_birth


def serialize_user(user: User) -> UserPublic:
    return UserPublic(
        email=cast(str, user.email),
        display_name=user.display_name,
        role=cast(str, user.role),
        email_verified=user.email_verified_at is not None,
        created_at=user.created_at,
    )


def audit(
    db: AsyncSession,
    user_id: str | None,
    action: str,
    request: Request | None = None,
    metadata: dict | None = None,
) -> None:
    ip_address = None

    if request is not None and request.client is not None:
        ip_address = request.client.host

    db.add(
        AuditEvent(
            user_id=user_id,
            action=action,
            ip_address=ip_address,
            extra=metadata or {},
        )
    )


async def ensure_bootstrap_admin() -> None:
    """Create an initial administrator from environment variables.

    This is intended for first-run provisioning only. The password should be
    rotated after the first login.
    """

    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
    date_value = os.getenv(
        "BOOTSTRAP_ADMIN_DATE_OF_BIRTH",
        "1990-01-01",
    )

    if not email or not password:
        return

    date_of_birth = parse_bootstrap_date(date_value)

    async with SessionLocal() as db:
        existing_admin = await db.scalar(
            select(User.id).where(User.role == "admin")
        )

        if existing_admin is not None:
            return

        user = User(
            email=email,
            password_hash=hash_password(password),
            display_name="Administrator",
            role="admin",
            date_of_birth=date_of_birth,
            email_verified_at=utcnow(),
        )
        db.add(user)
        await db.flush()
        db.add(UserPreference(user_id=user.id))
        db.add(
            AuditEvent(
                user_id=user.id,
                action="account.bootstrap_admin_created",
            )
        )
        await db.commit()


async def find_user_by_email(
    db: AsyncSession,
    email: str,
) -> User | None:
    result = await db.execute(
        select(User).where(User.email == email.strip().lower())
    )

    return result.scalar_one_or_none()


async def request_email_verification(
    db: AsyncSession,
    email: str,
    request: Request,
) -> str | None:
    """Issue a verification token for an existing unverified account.

    The caller always returns the same response so the endpoint does not reveal
    whether an account exists.
    """

    result = await db.execute(
        select(User).where(User.email == email.strip().lower())
    )
    user = result.scalar_one_or_none()

    if user is None or user.email_verified_at is not None:
        return None

    token = await issue_email_token(
        db,
        user,
        purpose="verify_email",
        ttl_hours=EMAIL_TOKEN_TTL_HOURS,
    )
    audit(db, user.id, "account.verification_resent", request)

    return token


async def register_user(
    db: AsyncSession,
    payload: RegisterRequest,
    request: Request,
) -> tuple[User, str]:
    if not settings.allow_public_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Public registration is currently disabled. "
                "Contact the administrator for access."
            ),
        )

    email = str(payload.email).lower()
    existing = await db.scalar(
        select(User.id).where(User.email == email)
    )

    if existing is not None:
        raise _conflict(
            "An account with this email already exists."
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        role="user",
        date_of_birth=payload.date_of_birth,
    )

    db.add(user)
    await db.flush()

    db.add(UserPreference(user_id=user.id))

    verification_token = await issue_email_token(
        db,
        user,
        purpose="verify_email",
        ttl_hours=EMAIL_TOKEN_TTL_HOURS,
    )

    audit(
        db,
        user.id,
        "account.registered",
        request,
        {"email_verified": False},
    )

    await db.commit()
    await db.refresh(user)

    return user, verification_token


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
) -> User:
    normalized_email = email.strip().lower()
    result = await db.execute(
        select(User).where(User.email == normalized_email)
    )
    user = result.scalar_one_or_none()

    if user is None:
        verify_password(_DUMMY_PASSWORD_HASH, password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not verify_password(user.password_hash, password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is disabled.",
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    return user


async def issue_email_token(
    db: AsyncSession,
    user: User,
    *,
    purpose: str,
    ttl_hours: int,
) -> str:
    await db.execute(
        delete(EmailToken).where(
            EmailToken.user_id == user.id,
            EmailToken.purpose == purpose,
            EmailToken.used_at.is_(None),
        )
    )

    raw_token = generate_token()
    now = utcnow()

    db.add(
        EmailToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_token(raw_token),
            created_at=now,
            expires_at=now + timedelta(hours=ttl_hours),
        )
    )

    return raw_token


async def _consume_email_token(
    db: AsyncSession,
    raw_token: str,
    purpose: str,
) -> EmailToken:
    result = await db.execute(
        select(EmailToken).where(
            EmailToken.token_hash == hash_token(raw_token),
            EmailToken.purpose == purpose,
        )
    )
    token = result.scalar_one_or_none()

    if (
        token is None
        or token.used_at is not None
        or as_utc(token.expires_at) <= utcnow()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This token is invalid or has expired.",
        )

    token.used_at = utcnow()

    return token


async def verify_email(
    db: AsyncSession,
    raw_token: str,
    request: Request,
) -> User:
    token = await _consume_email_token(
        db,
        raw_token,
        "verify_email",
    )
    user = await db.get(User, token.user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This token is invalid or has expired.",
        )

    user.email_verified_at = utcnow()
    audit(db, user.id, "account.email_verified", request)

    await db.commit()

    return user


async def request_password_reset(
    db: AsyncSession,
    email: str,
    request: Request,
) -> str | None:
    result = await db.execute(
        select(User).where(User.email == email.strip().lower())
    )
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        return None

    token = await issue_email_token(
        db,
        user,
        purpose="reset_password",
        ttl_hours=PASSWORD_RESET_TTL_HOURS,
    )

    audit(db, user.id, "account.password_reset_requested", request)

    return token


async def reset_password(
    db: AsyncSession,
    raw_token: str,
    new_password: str,
    request: Request,
) -> None:
    token = await _consume_email_token(
        db,
        raw_token,
        "reset_password",
    )
    user = await db.get(User, token.user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This token is invalid or has expired.",
        )

    user.password_hash = hash_password(new_password)

    await db.execute(
        delete(AuthSession).where(AuthSession.user_id == user.id)
    )

    audit(db, user.id, "account.password_reset", request)

    await db.commit()


async def change_password(
    db: AsyncSession,
    user: User,
    current_password: str,
    new_password: str,
    current_session_id: str,
    request: Request,
) -> None:
    if not verify_password(user.password_hash, current_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    user.password_hash = hash_password(new_password)

    result = await db.execute(
        select(AuthSession).where(
            AuthSession.user_id == user.id,
            AuthSession.id != current_session_id,
        )
    )

    for session in result.scalars().all():
        await revoke_session(db, session)

    audit(db, user.id, "account.password_changed", request)

    await db.commit()


async def delete_account(
    db: AsyncSession,
    user: User,
    password: str,
    request: Request,
) -> None:
    if not verify_password(user.password_hash, password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password is incorrect.",
        )

    audit(db, user.id, "account.deleted", request)

    await db.delete(user)
    await db.commit()


async def export_user_data(
    db: AsyncSession,
    user: User,
) -> dict:
    conversations = (
        await db.execute(
            select(Conversation)
            .where(Conversation.user_id == user.id)
            .order_by(Conversation.created_at)
        )
    ).scalars().all()

    conversation_ids = [item.id for item in conversations]
    messages = []

    if conversation_ids:
        messages = (
            await db.execute(
                select(Message)
                .where(
                    Message.conversation_id.in_(conversation_ids)
                )
                .order_by(Message.created_at)
            )
        ).scalars().all()

    preferences = await db.get(UserPreference, user.id)
    usage = (
        await db.execute(
            select(UsageRecord).where(UsageRecord.user_id == user.id)
        )
    ).scalars().all()
    documents = (
        await db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.user_id == user.id
            )
        )
    ).scalars().all()
    agents = (
        await db.execute(
            select(Agent).where(Agent.user_id == user.id)
        )
    ).scalars().all()

    return {
        "account": {
            "email": user.email,
            "display_name": user.display_name,
            "role": user.role,
            "created_at": user.created_at.isoformat(),
            "email_verified": user.email_verified_at is not None,
        },
        "preferences": (
            {
                "theme": preferences.theme,
                "language": preferences.language,
                "store_history": preferences.store_history,
                "retention_days": preferences.retention_days,
                "reduce_motion": preferences.reduce_motion,
            }
            if preferences
            else None
        ),
        "conversations": [
            {
                "id": item.id,
                "title": item.title,
                "module": item.module,
                "provider_ids": item.provider_ids,
                "created_at": item.created_at.isoformat(),
                "updated_at": item.updated_at.isoformat(),
            }
            for item in conversations
        ],
        "messages": [
            {
                "conversation_id": item.conversation_id,
                "role": item.role,
                "content": item.content,
                "provider": item.provider,
                "model": item.model,
                "status": item.status,
                "created_at": item.created_at.isoformat(),
            }
            for item in messages
        ],
        "usage": [
            {
                "provider": item.provider,
                "model": item.model,
                "status": item.status,
                "input_tokens": item.input_tokens,
                "output_tokens": item.output_tokens,
                "cost_usd": item.cost_usd,
                "created_at": item.created_at.isoformat(),
            }
            for item in usage
        ],
        "knowledge_documents": [
            {
                "id": item.id,
                "title": item.title,
                "filename": item.filename,
                "size_bytes": item.size_bytes,
                "created_at": item.created_at.isoformat(),
            }
            for item in documents
        ],
        "agents": [
            {
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "provider_id": item.provider_id,
            }
            for item in agents
        ],
    }
