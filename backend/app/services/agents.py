"""Controlled agent workspace services."""

from __future__ import annotations

import uuid
from typing import cast

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import utcnow
from app.db.models import Agent, Conversation, Message, User
from app.schemas.agent import (
    AgentCreate,
    AgentPublic,
    AgentRunResponse,
    AgentUpdate,
)
from app.services.modules import build_prompt
from app.services.orchestration import execute_provider
from app.services.usage import add_usage, ensure_quota


def to_agent_public(agent: Agent) -> AgentPublic:
    return AgentPublic(
        id=agent.id,
        name=agent.name,
        description=agent.description,
        instructions=agent.instructions,
        provider_id=agent.provider_id,
        enabled=agent.enabled,
        created_at=agent.created_at,
        updated_at=agent.updated_at,
    )


async def list_agents(
    db: AsyncSession,
    user: User,
) -> tuple[list[AgentPublic], int]:
    total = await db.scalar(
        select(func.count())
        .select_from(Agent)
        .where(Agent.user_id == user.id)
    ) or 0

    result = await db.execute(
        select(Agent)
        .where(Agent.user_id == user.id)
        .order_by(Agent.created_at.desc())
    )

    return [to_agent_public(agent) for agent in result.scalars().all()], int(total)


async def get_agent(
    db: AsyncSession,
    user: User,
    agent_id: str,
) -> Agent:
    result = await db.execute(
        select(Agent).where(
            Agent.id == agent_id,
            Agent.user_id == user.id,
        )
    )
    agent = result.scalar_one_or_none()

    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found.",
        )

    return agent


async def create_agent(
    db: AsyncSession,
    user: User,
    payload: AgentCreate,
) -> AgentPublic:
    existing = await db.scalar(
        select(Agent.id).where(
            Agent.user_id == user.id,
            Agent.name == payload.name,
        )
    )

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An agent with this name already exists.",
        )

    agent = Agent(
        user_id=user.id,
        name=payload.name,
        description=payload.description,
        instructions=payload.instructions,
        provider_id=payload.provider_id,
        enabled=payload.enabled,
    )

    db.add(agent)
    await db.commit()
    await db.refresh(agent)

    return to_agent_public(agent)


async def update_agent(
    db: AsyncSession,
    user: User,
    agent_id: str,
    payload: AgentUpdate,
) -> AgentPublic:
    agent = await get_agent(db, user, agent_id)
    changes = payload.model_dump(exclude_unset=True)

    for field, value in changes.items():
        if value is not None:
            setattr(agent, field, value)

    agent.updated_at = utcnow()

    await db.commit()
    await db.refresh(agent)

    return to_agent_public(agent)


async def delete_agent(
    db: AsyncSession,
    user: User,
    agent_id: str,
) -> None:
    agent = await get_agent(db, user, agent_id)

    await db.delete(agent)
    await db.commit()


async def run_agent(
    db: AsyncSession,
    user: User,
    agent_id: str,
    task: str,
) -> AgentRunResponse:
    agent = await get_agent(db, user, agent_id)

    if not agent.enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This agent is disabled.",
        )

    await ensure_quota(db, user, requested=1)

    conversation = Conversation(
        user_id=user.id,
        title=f"{agent.name}: {task[:60]}",
        module="agents",
        provider_ids=[agent.provider_id],
    )

    db.add(conversation)
    await db.flush()

    request_group = uuid.uuid4().hex
    prompt = build_prompt(
        "agents",
        task,
        instructions=cast(str, agent.instructions),
    )

    db.add(
        Message(
            conversation_id=conversation.id,
            role="user",
            content=task,
            status="success",
            request_group=request_group,
        )
    )

    result = await execute_provider(agent.provider_id, prompt)
    usage = result.usage

    db.add(
        Message(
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
        )
    )
    add_usage(db, user.id, conversation.id, result)

    conversation.updated_at = utcnow()
    await db.commit()
    await db.refresh(conversation)

    return AgentRunResponse(
        conversation_id=conversation.id,
        agent=to_agent_public(agent),
        result=result,
    )
