
import asyncio
import logging
import math
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app.api.v1.router import router as v1_router
from app.config.providers import PROVIDER_IDS
from app.config.settings import settings
from app.core.errors import install_exception_handlers
from app.core.http_client import create_http_client
from app.core.middleware import (
    BodySizeLimitMiddleware,
    RequestIDMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.production import validate_production_settings
from app.core.throttle import create_throttle
from app.db.session import dispose_db, init_db
from app.providers.catalog import list_provider_catalog
from app.providers.errors import (
    ProviderAuthenticationError,
    ProviderConnectionError,
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from app.providers.factory import ProviderFactory
from app.providers.lifecycle import (
    ProviderLifecycleInfo,
    ProviderLifecycleManager,
)
from app.providers.models import ProviderRequest, ProviderResponse
from app.providers.registry import registry
from app.services.accounts import ensure_bootstrap_admin
from app.services.email import create_email_sender
from app.version import APP_VERSION


logger = logging.getLogger("ai_universe.startup")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application-scoped resources."""

    validate_production_settings()

    await init_db()

    throttle = await create_throttle()
    app.state.throttle = throttle
    app.state.email_sender = create_email_sender()

    # The bootstrap helper is a no-op unless all BOOTSTRAP_ADMIN_* variables
    # are present. It runs after migrations in production and after schema
    # creation in local development.
    await ensure_bootstrap_admin()

    http_client = create_http_client(
        timeout=settings.api_timeout,
        allow_localhost=settings.environment == "development",
    )

    app.state.http_client = http_client

    try:
        registry.set_http_client(http_client)

        for provider_id in PROVIDER_IDS:
            config = registry.get_provider_config(provider_id)

            if not (config.enabled and config.has_api_key):
                continue

            if not ProviderFactory.supports_provider(provider_id):
                logger.warning(
                    "Configured provider has no implementation",
                    extra={"provider": provider_id},
                )
                continue

            try:
                registry.register_configured_provider(provider_id)
            except ValueError:
                logger.exception(
                    "Configured provider could not be registered",
                    extra={"provider": provider_id},
                )

        yield
    finally:
        registry.set_http_client(None)
        await http_client.aclose()
        await throttle.aclose()
        await dispose_db()


app = FastAPI(
    title="AI UNIVERSE API",
    description="Central backend for AI UNIVERSE",
    version=APP_VERSION,
    lifespan=lifespan,
)


if settings.trusted_hosts:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.trusted_hosts,
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
    expose_headers=["X-Request-ID"],
)

app.add_middleware(
    SecurityHeadersMiddleware,
    hsts=(
        settings.environment not in {"development", "testing"}
        and settings.session_cookie_secure
    ),
)
app.add_middleware(
    BodySizeLimitMiddleware,
    max_bytes=settings.max_request_bytes,
)
app.add_middleware(RequestIDMiddleware)

install_exception_handlers(app)

app.include_router(v1_router, prefix="/api")


lifecycle_manager = ProviderLifecycleManager(registry)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)
    provider: str = "mock"


class ChatResponse(BaseModel):
    reply: str
    provider: str
    model: str


class MultiChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)
    providers: list[str] = Field(min_length=2, max_length=5)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Message cannot be empty.")

        return normalized

    @field_validator("providers")
    @classmethod
    def validate_providers(cls, value: list[str]) -> list[str]:
        normalized: list[str] = []

        for provider in value:
            if not isinstance(provider, str) or not provider.strip():
                raise ValueError(
                    "Provider names must be non-empty strings."
                )

            provider_name = provider.strip()

            if provider_name != provider:
                raise ValueError(
                    "Provider names cannot contain surrounding whitespace."
                )

            if provider_name in normalized:
                raise ValueError(
                    "Duplicate providers are not allowed."
                )

            normalized.append(provider_name)

        return normalized


class MultiChatError(BaseModel):
    code: str
    message: str
    retryable: bool = False
    retry_after: float | None = None


class MultiChatResult(BaseModel):
    provider: str
    model: str | None = None
    status: Literal["success", "error"]
    reply: str | None = None
    error: MultiChatError | None = None


class MultiChatResponse(BaseModel):
    results: list[MultiChatResult]
    total: int
    succeeded: int
    failed: int


def get_provider_error_details(
    error: ProviderError,
) -> MultiChatError:
    """Convert provider exceptions into safe, structured error details."""

    if isinstance(error, ProviderAuthenticationError):
        code = "provider_authentication_failed"
        message = "Provider authentication failed."

    elif isinstance(error, ProviderRateLimitError):
        code = "provider_rate_limit"
        message = "Provider rate limit was reached."

    elif isinstance(error, ProviderTimeoutError):
        code = "provider_timeout"
        message = "Provider request timed out."

    elif isinstance(error, ProviderConnectionError):
        code = "provider_connection_failed"
        message = "Provider connection failed."

    elif isinstance(error, ProviderResponseError):
        code = "provider_invalid_response"
        message = "Provider returned an invalid response."

    else:
        code = "provider_error"
        message = "AI provider error."

    return MultiChatError(
        code=code,
        message=message,
        retryable=error.retryable,
        retry_after=error.retry_after,
    )


def create_provider_error_response(
    error: ProviderError,
) -> JSONResponse:
    """Convert provider exceptions into safe, structured API errors."""

    if isinstance(error, ProviderAuthenticationError):
        status_code = 502
        error_code = "provider_authentication_failed"
        message = "Provider authentication failed."

    elif isinstance(error, ProviderRateLimitError):
        status_code = 429
        error_code = "provider_rate_limit"
        message = "Provider rate limit was reached."

    elif isinstance(error, ProviderTimeoutError):
        status_code = 504
        error_code = "provider_timeout"
        message = "Provider request timed out."

    elif isinstance(error, ProviderConnectionError):
        status_code = 503
        error_code = "provider_connection_failed"
        message = "Provider connection failed."

    elif isinstance(error, ProviderResponseError):
        status_code = 502
        error_code = "provider_invalid_response"
        message = "Provider returned an invalid response."

    else:
        status_code = 502
        error_code = "provider_error"
        message = "AI provider error."

    error_data = {
        "code": error_code,
        "message": message,
        "provider": error.provider,
        "retryable": error.retryable,
        "retry_after": error.retry_after,
    }

    headers = {}

    if error.retry_after is not None:
        headers["Retry-After"] = str(math.ceil(error.retry_after))

    return JSONResponse(
        status_code=status_code,
        content={"error": error_data},
        headers=headers,
    )


async def execute_provider_request(
    provider_name: str,
    message: str,
) -> MultiChatResult:
    """Execute one provider request and isolate its failures."""

    try:
        provider = registry.get(provider_name)

    except ValueError:
        return MultiChatResult(
            provider=provider_name,
            status="error",
            error=MultiChatError(
                code="provider_not_registered",
                message="Provider is not registered or available.",
            ),
        )

    try:
        response = await provider.generate(
            ProviderRequest(message=message)
        )

        if not isinstance(response, ProviderResponse):
            raise ProviderResponseError(
                "Provider returned an invalid response type.",
                provider=provider_name,
            )

        if response.provider != provider.provider_name:
            raise ProviderResponseError(
                "Provider response identity does not match.",
                provider=provider_name,
            )

        return MultiChatResult(
            provider=response.provider,
            model=response.model,
            status="success",
            reply=response.content,
        )

    except ProviderError as error:
        return MultiChatResult(
            provider=provider_name,
            model=provider.model_name,
            status="error",
            error=get_provider_error_details(error),
        )

    except Exception:
        return MultiChatResult(
            provider=provider_name,
            model=provider.model_name,
            status="error",
            error=MultiChatError(
                code="provider_internal_error",
                message="An unexpected provider error occurred.",
            ),
        )


@app.get("/")
async def root():
    return {
        "project": "AI UNIVERSE",
        "status": "online",
        "version": APP_VERSION,
    }


@app.get("/api/health")
async def health():
    return {
        "status": "healthy",
        "backend": "FastAPI",
        "message": "AI UNIVERSE backend is running",
    }


@app.get("/api/providers")
async def list_providers():
    return {
        "providers": registry.list_providers()
    }


@app.get("/api/providers/catalog")
async def get_provider_catalog():
    providers = list_provider_catalog()

    return {
        "total": len(providers),
        "providers": providers,
    }


@app.get("/api/providers/lifecycle")
async def get_provider_lifecycle_list():
    statuses = lifecycle_manager.list_statuses()

    return {
        "total": len(statuses),
        "providers": [
            status.model_dump(mode="json")
            for status in statuses
        ],
    }


@app.get(
    "/api/providers/{provider_id}/lifecycle",
    response_model=ProviderLifecycleInfo,
)
async def get_provider_lifecycle(provider_id: str):
    try:
        return lifecycle_manager.get_status(provider_id)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if not settings.enable_legacy_api:
        raise HTTPException(
            status_code=404,
            detail="Legacy API is disabled.",
        )

    try:
        provider = registry.get(request.provider)
        reply = await provider.chat(request.message)

        return {
            "reply": reply,
            "provider": provider.provider_name,
            "model": provider.model_name,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except ProviderError as error:
        return create_provider_error_response(error)

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="AI provider error.",
        ) from None


@app.post(
    "/api/chat/multi",
    response_model=MultiChatResponse,
)
async def multi_chat(request: MultiChatRequest):
    """Send one message to multiple providers concurrently."""

    if not settings.enable_legacy_api:
        raise HTTPException(
            status_code=404,
            detail="Legacy API is disabled.",
        )

    tasks = [
        execute_provider_request(
            provider_name=provider_name,
            message=request.message,
        )
        for provider_name in request.providers
    ]

    results = await asyncio.gather(*tasks)

    succeeded = sum(
        result.status == "success"
        for result in results
    )

    failed = len(results) - succeeded

    return MultiChatResponse(
        results=results,
        total=len(results),
        succeeded=succeeded,
        failed=failed,
    )
