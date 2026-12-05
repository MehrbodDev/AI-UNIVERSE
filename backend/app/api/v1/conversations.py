"""Persistent conversation API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import (
    AuthContext,
    get_current_auth,
    require_csrf,
)
from app.core.throttle import Throttle, get_throttle
from app.db.session import get_db
from app.schemas.conversation import (
    ConversationCreate,
    ConversationDetail,
    ConversationListResponse,
    ConversationSummary,
    ConversationUpdate,
    RetryMessageRequest,
    RetryMessageResponse,
    SendMessageRequest,
    SendMessageResponse,
    WorkspaceModule,
)
from app.services import conversations


router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    module: WorkspaceModule | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_archived: bool = Query(default=False),
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    return await conversations.list_conversations(
        db,
        auth.user,
        module=module,
        search=search,
        limit=limit,
        offset=offset,
        include_archived=include_archived,
    )


@router.post(
    "",
    response_model=ConversationSummary,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: ConversationCreate,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    return await conversations.create_conversation(
        db,
        auth.user,
        payload,
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    return await conversations.get_conversation_detail(
        db,
        auth.user,
        conversation_id,
    )


@router.patch("/{conversation_id}", response_model=ConversationSummary)
async def update_conversation(
    conversation_id: str,
    payload: ConversationUpdate,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    return await conversations.update_conversation(
        db,
        auth.user,
        conversation_id,
        payload,
    )


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    await conversations.delete_conversation(
        db,
        auth.user,
        conversation_id,
    )

    return {"status": "deleted"}


@router.post(
    "/{conversation_id}/messages",
    response_model=SendMessageResponse,
)
async def send_message(
    conversation_id: str,
    payload: SendMessageRequest,
    auth: AuthContext = Depends(require_csrf),
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    return await conversations.send_message(
        db,
        auth.user,
        conversation_id,
        payload,
        throttle=throttle,
    )


@router.post(
    "/{conversation_id}/messages/{message_id}/retry",
    response_model=RetryMessageResponse,
)
async def retry_message(
    conversation_id: str,
    message_id: str,
    payload: RetryMessageRequest,
    auth: AuthContext = Depends(require_csrf),
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    results = await conversations.retry_message(
        db,
        auth.user,
        conversation_id,
        message_id,
        payload,
        throttle=throttle,
    )

    return RetryMessageResponse(results=results)
