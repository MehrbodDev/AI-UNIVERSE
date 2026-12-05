"""Controlled agent API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import (
    AuthContext,
    get_current_auth,
    require_csrf,
)
from app.core.throttle import Throttle, get_throttle
from app.db.session import get_db
from app.schemas.agent import (
    AgentCreate,
    AgentListResponse,
    AgentPublic,
    AgentRunRequest,
    AgentRunResponse,
    AgentUpdate,
)
from app.services import agents


router = APIRouter(prefix="/agents", tags=["Agents"])


@router.get("", response_model=AgentListResponse)
async def list_agents(
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    items, total = await agents.list_agents(db, auth.user)

    return AgentListResponse(agents=items, total=total)


@router.post(
    "",
    response_model=AgentPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_agent(
    payload: AgentCreate,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    return await agents.create_agent(db, auth.user, payload)


@router.get("/{agent_id}", response_model=AgentPublic)
async def get_agent(
    agent_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    agent = await agents.get_agent(db, auth.user, agent_id)

    return agents.to_agent_public(agent)


@router.patch("/{agent_id}", response_model=AgentPublic)
async def update_agent(
    agent_id: str,
    payload: AgentUpdate,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    return await agents.update_agent(
        db,
        auth.user,
        agent_id,
        payload,
    )


@router.delete("/{agent_id}")
async def delete_agent(
    agent_id: str,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    await agents.delete_agent(db, auth.user, agent_id)

    return {"status": "deleted"}


@router.post("/{agent_id}/run", response_model=AgentRunResponse)
async def run_agent(
    agent_id: str,
    payload: AgentRunRequest,
    auth: AuthContext = Depends(require_csrf),
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    return await agents.run_agent(
        db,
        auth.user,
        agent_id,
        payload.task,
        throttle=throttle,
    )
