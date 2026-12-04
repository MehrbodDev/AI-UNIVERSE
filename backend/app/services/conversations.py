"""Persistent conversation services."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import cast

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.throttle import Throttle
from app.db.base import utcnow
from app.db.models import (
    Conversation,
    Message,
    User,
    UserPreference,
)
from app.providers.models import ProviderMessage
from app.providers.registry import registry
from app.schemas.conversation import (
    ConversationCreate,
    ConversationDetail,
    ConversationListResponse,
    ConversationSummary,
    ConversationUpdate,
    MessagePublic,
    ProviderResult,
    RetryMessageRequest,
    SendMessageRequest,
    SendMessageResponse,
    WorkspaceModule,
)
from app.services.conversation_context import (
    REPLY_TO_USER_MESSAGE,
    RETRY_OF_USER_MESSAGE,
    build_provider_history,
)
from app.services.modules import build_system_prompt
from app.services.orchestration import execute_providers
from app.services.usage import (
    ensure_quota,
    release_spend,
    reserve_spend,
    settle_spend,
)


def _require_available_providers(provider_ids: list[str]) -> None:
    """Reject provider IDs that are not registered in this runtime."""

    missing = sorted(
        provider_id
        for provider_id in set(provider_ids)
        if not registry.has_provider(provider_id)
    )

    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "One or more selected providers are not registered or "
                "available."
            ),
        )


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Conversation not found.",
    )


def default_title(module: WorkspaceModule) -> str:
    labels = {
        "chat": "New chat",
        "arena": "New comparison",
        "research": "New research session",
        "classroom": "New learning session",
        "code": "New code session",
        "creative": "New creative session",
        "agents": "New agent session",
        "knowledge": "New knowledge session",
    }

    return labels.get(module, "New conversation")


async def get_conversation(
    db: AsyncSession,
    user: User,
    conversation_id: str,
    *,
    with_messages: bool = False,
) -> Conversation:
    await purge_expired_conversations(db, user)

    statement = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == user.id,
    )

    if with_messages:
        statement = statement.options(
            selectinload(Conversation.messages)
        )

    result = await db.execute(statement)
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise _not_found()

    return conversation


async def message_count(
    db: AsyncSession,
    conversation_id: str,
) -> int:
    count = await db.scalar(
        select(func.count())
        .select_from(Message)
        .where(Message.conversation_id == conversation_id)
    )

    return int(count or 0)


def to_message_public(message: Message) -> MessagePublic:
    metadata = message.extra

    if not isinstance(metadata, dict):
        metadata = {}

    retry_of = metadata.get(RETRY_OF_USER_MESSAGE)

    if not isinstance(retry_of, str):
        retry_of = None

    return MessagePublic(
        id=message.id,
        role=cast(str, message.role),
        content=message.content,
        provider=message.provider,
        model=message.model,
        status=cast(str, message.status),
        error_code=message.error_code,
        error_message=message.error_message,
        duration_ms=message.duration_ms,
        input_tokens=message.input_tokens,
        output_tokens=message.output_tokens,
        cost_usd=message.cost_usd,
        request_group=message.request_group,
        retry_of=retry_of,
        created_at=message.created_at,
    )


def to_summary(
    conversation: Conversation,
    count: int,
) -> ConversationSummary:
    return ConversationSummary(
        id=conversation.id,
        title=conversation.title,
        module=cast(WorkspaceModule, conversation.module),
        provider_ids=list(conversation.provider_ids or []),
        archived=conversation.archived,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=count,
    )


async def purge_expired_conversations(
    db: AsyncSession,
    user: User,
) -> None:
    preference = await db.get(UserPreference, user.id)

    if preference is None:
        return

    cutoff = utcnow() - timedelta(days=preference.retention_days)

    await db.execute(
        delete(Conversation).where(
            Conversation.user_id == user.id,
            Conversation.updated_at < cutoff,
        )
    )
    await db.commit()


async def list_conversations(
    db: AsyncSession,
    user: User,
    *,
    module: WorkspaceModule | None,
    search: str | None,
    limit: int,
    offset: int,
    include_archived: bool,
) -> ConversationListResponse:
    await purge_expired_conversations(db, user)

    conditions = [Conversation.user_id == user.id]

    if module is not None:
        conditions.append(Conversation.module == module)

    if not include_archived:
        conditions.append(Conversation.archived.is_(False))

    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Conversation.title.ilike(pattern),
                Conversation.messages.any(
                    Message.content.ilike(pattern)
                ),
            )
        )

    total = await db.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(*conditions)
    ) or 0

    count_subquery = (
        select(
            Message.conversation_id,
            func.count().label("message_count"),
        )
        .group_by(Message.conversation_id)
        .subquery()
    )

    result = await db.execute(
        select(
            Conversation,
            func.coalesce(
                count_subquery.c.message_count,
                0,
            ).label("message_count"),
        )
        .outerjoin(
            count_subquery,
            count_subquery.c.conversation_id == Conversation.id,
        )
        .where(*conditions)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )

    conversations = [
        to_summary(conversation, int(count))
        for conversation, count in result.all()
    ]

    return ConversationListResponse(
        conversations=conversations,
        total=int(total),
        limit=limit,
        offset=offset,
    )


async def create_conversation(
    db: AsyncSession,
    user: User,
    payload: ConversationCreate,
) -> ConversationSummary:
    _require_available_providers(payload.provider_ids)

    conversation = Conversation(
        user_id=user.id,
        title=payload.title or default_title(payload.module),
        module=payload.module,
        provider_ids=payload.provider_ids,
    )

    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)

    return to_summary(conversation, 0)


async def get_conversation_detail(
    db: AsyncSession,
    user: User,
    conversation_id: str,
) -> ConversationDetail:
    conversation = await get_conversation(
        db,
        user,
        conversation_id,
        with_messages=True,
    )

    return ConversationDetail(
        **to_summary(
            conversation,
            len(conversation.messages),
        ).model_dump(),
        messages=[
            to_message_public(message)
            for message in conversation.messages
        ],
    )


async def update_conversation(
    db: AsyncSession,
    user: User,
    conversation_id: str,
    payload: ConversationUpdate,
) -> ConversationSummary:
    conversation = await get_conversation(db, user, conversation_id)
    changes = payload.model_dump(exclude_unset=True)

    if (
        "provider_ids" in changes
        and changes["provider_ids"] is not None
    ):
        _require_available_providers(changes["provider_ids"])

    if "title" in changes and changes["title"] is not None:
        conversation.title = changes["title"]

    if "provider_ids" in changes and changes["provider_ids"] is not None:
        conversation.provider_ids = changes["provider_ids"]

    if "archived" in changes and changes["archived"] is not None:
        conversation.archived = changes["archived"]

    conversation.updated_at = utcnow()

    await db.commit()
    await db.refresh(conversation)

    return to_summary(
        conversation,
        await message_count(db, conversation.id),
    )


async def delete_conversation(
    db: AsyncSession,
    user: User,
    conversation_id: str,
) -> None:
    conversation = await get_conversation(db, user, conversation_id)

    await db.delete(conversation)
    await db.commit()


async def _store_assistant_results(
    db: AsyncSession,
    conversation: Conversation,
    results: list[ProviderResult],
    request_group: str,
    *,
    reply_to: str | None = None,
    retry_of: str | None = None,
) -> None:
    for result in results:
        usage = result.usage
        metadata: dict[str, str] = {}

        if reply_to is not None:
            metadata[REPLY_TO_USER_MESSAGE] = reply_to

        if retry_of is not None:
            metadata[RETRY_OF_USER_MESSAGE] = retry_of

        message = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=result.reply or "",
            provider=result.provider,
            model=result.model,
            status=result.status,
            error_code=result.error.code if result.error else None,
            error_message=(
                result.error.message if result.error else None
            ),
            duration_ms=result.duration_ms,
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            cost_usd=usage.cost_usd if usage else None,
            request_group=request_group,
            extra=metadata,
        )

        db.add(message)

    return


async def _history_enabled(
    db: AsyncSession,
    user: User,
) -> bool:
    preference = await db.get(UserPreference, user.id)

    return preference.store_history if preference else True


async def _conversation_messages(
    db: AsyncSession,
    conversation_id: str,
    *,
    before: Message | None = None,
) -> list[Message]:
    """Load stored messages in stable order, optionally before one message."""

    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at, Message.id)
    )
    messages = list(result.scalars().all())

    if before is None:
        return messages

    for index, message in enumerate(messages):
        if message.id == before.id:
            return messages[:index]

    return messages


def _require_supported_model(
    model: str | None,
    provider_ids: list[str],
) -> None:
    """Reject arbitrary client model overrides not configured at runtime."""

    if model is None:
        return

    for provider_id in provider_ids:
        provider = registry.get(provider_id)

        if model != provider.model_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "The requested model is not configured for the selected "
                    "provider."
                ),
            )


def _registered_provider_count() -> int:
    return len(registry.list_providers())


def _history_by_provider(
    messages: list[Message],
    provider_ids: list[str],
) -> dict[str, list[ProviderMessage]]:
    """Build separate, bounded history for every selected provider."""

    return {
        provider_id: build_provider_history(messages, provider_id)
        for provider_id in provider_ids
    }


async def send_message(
    db: AsyncSession,
    user: User,
    conversation_id: str,
    payload: SendMessageRequest,
    *,
    throttle: Throttle | None = None,
) -> SendMessageResponse:
    conversation = await get_conversation(db, user, conversation_id)
    _require_available_providers(payload.provider_ids)
    _require_supported_model(payload.model, payload.provider_ids)

    if (
        conversation.module in {"chat", "arena"}
        and len(payload.provider_ids) < 2
        and _registered_provider_count() >= 2
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Chat and Arena requests require at least two providers."
            ),
        )

    await ensure_quota(
        db,
        user,
        requested=len(payload.provider_ids),
        throttle=throttle,
    )

    reservation = await reserve_spend(
        db,
        user,
        payload.provider_ids,
        model=payload.model,
    )

    request_group = uuid.uuid4().hex
    store_history = await _history_enabled(db, user)
    system = build_system_prompt(
        cast(WorkspaceModule, conversation.module),
    )
    history_by_provider = {}

    if store_history:
        history_by_provider = _history_by_provider(
            await _conversation_messages(db, conversation.id),
            payload.provider_ids,
        )

    user_message = Message(
        id=uuid.uuid4().hex,
        conversation_id=conversation.id,
        role="user",
        content=payload.message,
        status="success",
        request_group=request_group,
        created_at=utcnow(),
    )

    if store_history:
        db.add(user_message)

    try:
        results = await execute_providers(
            payload.provider_ids,
            payload.message,
            model=payload.model,
            system=system,
            history_by_provider=history_by_provider,
        )
    except Exception:
        await release_spend(db, user, reservation)
        raise

    if store_history:
        await _store_assistant_results(
            db,
            conversation,
            results,
            request_group,
            reply_to=user_message.id,
        )

        if conversation.title in {
            default_title(cast(WorkspaceModule, conversation.module)),
            "New conversation",
        }:
            conversation.title = payload.message[:80]

        conversation.provider_ids = payload.provider_ids
        conversation.updated_at = utcnow()

    await settle_spend(
        db,
        user,
        reservation,
        results,
        conversation_id=conversation.id,
    )

    await db.commit()

    if store_history:
        await db.refresh(conversation)

    return SendMessageResponse(
        user_message=to_message_public(user_message),
        request_group=request_group,
        results=results,
        conversation=to_summary(
            conversation,
            await message_count(db, conversation.id)
            if store_history
            else 0,
        ),
    )


async def retry_message(
    db: AsyncSession,
    user: User,
    conversation_id: str,
    message_id: str,
    payload: RetryMessageRequest,
    *,
    throttle: Throttle | None = None,
) -> list[ProviderResult]:
    conversation = await get_conversation(db, user, conversation_id)

    result = await db.execute(
        select(Message).where(
            Message.id == message_id,
            Message.conversation_id == conversation.id,
            Message.role == "user",
        )
    )
    source_message = result.scalar_one_or_none()

    if source_message is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User message not found.",
        )

    provider_ids = payload.provider_ids or list(
        conversation.provider_ids or []
    )

    if not provider_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No providers were selected for this conversation.",
        )

    _require_available_providers(provider_ids)
    _require_supported_model(payload.model, provider_ids)

    await ensure_quota(
        db,
        user,
        requested=len(provider_ids),
        throttle=throttle,
    )

    reservation = await reserve_spend(
        db,
        user,
        provider_ids,
        model=payload.model,
    )

    store_history = await _history_enabled(db, user)
    system = build_system_prompt(
        cast(WorkspaceModule, conversation.module),
    )
    history_by_provider = {}

    if store_history:
        history_by_provider = _history_by_provider(
            await _conversation_messages(
                db,
                conversation.id,
                before=source_message,
            ),
            provider_ids,
        )

    try:
        results = await execute_providers(
            provider_ids,
            source_message.content,
            model=payload.model,
            system=system,
            history_by_provider=history_by_provider,
        )
    except Exception:
        await release_spend(db, user, reservation)
        raise

    request_group = uuid.uuid4().hex

    if store_history:
        await _store_assistant_results(
            db,
            conversation,
            results,
            request_group,
            reply_to=source_message.id,
            retry_of=source_message.id,
        )

    await settle_spend(
        db,
        user,
        reservation,
        results,
        conversation_id=conversation.id,
    )

    conversation.updated_at = utcnow()
    await db.commit()

    return results
