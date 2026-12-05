"""System health and readiness routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.db.session import get_db
from app.providers.registry import registry
from app.version import APP_VERSION


router = APIRouter(prefix="/system", tags=["System"])

VERSION = APP_VERSION


@router.get("/info")
async def system_info():
    return {
        "name": settings.app_name,
        "version": VERSION,
        "environment": settings.environment,
        "registration_enabled": settings.allow_public_registration,
        "minimum_age": 18,
        "registered_providers": len(registry.list_providers()),
        "limits": {
            "daily_requests": settings.daily_request_quota,
            "requests_per_minute": settings.rate_limit_per_minute,
            "max_request_bytes": settings.max_request_bytes,
            "monthly_spend_limit_usd": settings.monthly_spend_limit_usd,
        },
    }


@router.get("/health")
async def health():
    return {"status": "healthy", "version": VERSION}


@router.get("/ready")
async def ready(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    checks = {
        "database": "ok",
        "redis": "ok",
        "registry": "ok",
    }
    healthy = True

    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        checks["database"] = "error"
        healthy = False

    throttle = getattr(request.app.state, "throttle", None)

    try:
        if throttle is None:
            raise RuntimeError("Throttle backend is not initialized.")

        await throttle.ping()
    except Exception:
        checks["redis"] = "error"
        healthy = False

    if not registry.list_providers():
        checks["registry"] = "empty"
        healthy = False

    return JSONResponse(
        status_code=(
            status.HTTP_200_OK
            if healthy
            else status.HTTP_503_SERVICE_UNAVAILABLE
        ),
        content={
            "status": "ready" if healthy else "not_ready",
            "checks": checks,
        },
    )
