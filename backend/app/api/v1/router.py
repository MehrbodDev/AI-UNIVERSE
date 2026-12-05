"""AI UNIVERSE versioned API router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    account,
    admin,
    agents,
    auth,
    conversations,
    knowledge,
    providers,
    system,
    usage,
)


router = APIRouter(prefix="/v1")

router.include_router(auth.router)
router.include_router(account.router)
router.include_router(conversations.router)
router.include_router(providers.router)
router.include_router(usage.router)
router.include_router(knowledge.router)
router.include_router(agents.router)
router.include_router(admin.router)
router.include_router(system.router)
