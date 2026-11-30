"""Authentication API routes."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth, require_csrf
from app.auth.sessions import (
    clear_auth_cookies,
    create_session,
    revoke_session,
    set_auth_cookies,
)
from app.config.settings import settings
from app.core.auth_throttle import login_throttle, login_throttle_key
from app.db.models import User
from app.db.session import get_db

from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenIssueResponse,
    UserPublic,
    VerifyEmailRequest,
)
from app.services import accounts


router = APIRouter(prefix="/auth", tags=["Authentication"])


def enforce_trusted_origin(request: Request) -> None:
    origin = request.headers.get("origin")

    if not origin:
        return

    if origin.rstrip("/") not in settings.cors_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Untrusted request origin.",
        )


async def _auth_response(
    db: AsyncSession,
    user: User,
    request: Request,
    response: Response,
    *,
    verification_token: str | None = None,
) -> AuthResponse:
    tokens = await create_session(db, user, request)
    await db.commit()

    set_auth_cookies(response, tokens)

    return AuthResponse(
        user=accounts.serialize_user(user),
        csrf_token=tokens.csrf_token,
        verification_token=(
            verification_token
            if settings.expose_dev_tokens
            else None
        ),
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    user, verification_token = await accounts.register_user(
        db,
        payload,
        request,
    )

    return await _auth_response(
        db,
        user,
        request,
        response,
        verification_token=verification_token,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    client_ip = request.client.host if request.client else "unknown"
    throttle_key = login_throttle_key(
        client_ip,
        str(payload.email),
    )
    login_throttle.check(throttle_key)

    try:
        user = await accounts.authenticate_user(
            db,
            str(payload.email),
            payload.password,
        )
    except HTTPException:
        login_throttle.record_failure(throttle_key)
        raise

    login_throttle.clear(throttle_key)

    return await _auth_response(db, user, request, response)


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    await revoke_session(db, auth.session)
    accounts.audit(
        db,
        auth.user.id,
        "account.logged_out",
        request,
    )
    await db.commit()

    clear_auth_cookies(response)

    return {"status": "logged_out"}


@router.get("/me", response_model=UserPublic)
async def me(
    auth: AuthContext = Depends(get_current_auth),
):
    return accounts.serialize_user(auth.user)


@router.post(
    "/password/forgot",
    response_model=TokenIssueResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    token = await accounts.request_password_reset(
        db,
        str(payload.email),
        request,
    )
    await db.commit()

    return TokenIssueResponse(
        dev_token=token if settings.expose_dev_tokens else None,
    )


@router.post("/password/reset")
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    await accounts.reset_password(
        db,
        payload.token,
        payload.new_password,
        request,
    )

    return {"status": "password_reset"}


@router.post("/email/verify")
async def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    user = await accounts.verify_email(db, payload.token, request)

    return {
        "status": "verified",
        "email": user.email,
    }


@router.post(
    "/email/resend",
    response_model=TokenIssueResponse,
)
async def resend_verification(
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    token = await accounts.issue_email_token(
        db,
        auth.user,
        purpose="verify_email",
        ttl_hours=accounts.EMAIL_TOKEN_TTL_HOURS,
    )
    await db.commit()

    return TokenIssueResponse(
        dev_token=token if settings.expose_dev_tokens else None,
    )
