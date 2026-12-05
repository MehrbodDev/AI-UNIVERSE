"""Authentication API routes."""

from __future__ import annotations

import logging
from urllib.parse import quote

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
from app.auth.tokens import hash_token
from app.config.settings import settings
from app.core.throttle import Throttle, get_throttle
from app.db.models import User
from app.db.session import get_db
from app.services.email import (
    EmailDeliveryError,
    EmailSender,
    get_email_sender,
)

from app.schemas.auth import (
    AcceptInvitationRequest,
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    RegistrationResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    TokenIssueResponse,
    UserPublic,
    VerifyEmailRequest,
)
from app.services import accounts, invitations


router = APIRouter(prefix="/auth", tags=["Authentication"])

logger = logging.getLogger("ai_universe.auth")


def _token_link(path: str, token: str) -> str:
    return (
        f"{settings.app_base_url.rstrip('/')}{path}"
        f"#token={quote(token, safe='')}"
    )


async def _send_required_email(
    sender: EmailSender,
    *,
    to: str,
    subject: str,
    text: str,
) -> None:
    if not sender.configured:
        return

    try:
        await sender.send(to, subject, text)
    except EmailDeliveryError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Email could not be sent. Try again later or contact "
                "an administrator."
            ),
        ) from error


async def _send_optional_email(
    sender: EmailSender,
    *,
    to: str,
    subject: str,
    text: str,
) -> None:
    if not sender.configured:
        return

    try:
        await sender.send(to, subject, text)
    except EmailDeliveryError:
        logger.warning(
            "Generic email delivery failure",
            extra={"recipient_domain": to.rsplit("@", 1)[-1]},
        )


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
) -> AuthResponse:
    tokens = await create_session(db, user, request)
    await db.commit()

    set_auth_cookies(response, tokens)

    return AuthResponse(
        user=accounts.serialize_user(user),
        csrf_token=tokens.csrf_token,
    )


@router.post(
    "/register",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    request: Request,
    email_sender: EmailSender = Depends(get_email_sender),
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    if not settings.allow_public_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Public registration is currently disabled. "
                "Contact the administrator for access."
            ),
        )

    client_ip = request.client.host if request.client else "unknown"
    allowed = await throttle.consume(
        f"register-ip:{client_ip}",
        limit=settings.registration_ip_max_requests,
        window_seconds=settings.registration_ip_window_seconds,
    )

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Try again later.",
            headers={"Retry-After": "60"},
        )

    email = str(payload.email).strip().lower()
    existing = await accounts.find_user_by_email(db, email)

    if existing is not None:
        await _send_required_email(
            email_sender,
            to=email,
            subject="AI UNIVERSE account notice",
            text=(
                "An account already exists for this address. "
                "Use the sign-in or password recovery page."
            ),
        )
        return RegistrationResponse(email=email)

    try:
        user, verification_token = await accounts.register_user(
            db,
            payload,
            request,
        )
    except HTTPException as error:
        if error.status_code != status.HTTP_409_CONFLICT:
            raise

        await _send_required_email(
            email_sender,
            to=email,
            subject="AI UNIVERSE account notice",
            text=(
                "An account already exists for this address. "
                "Use the sign-in or password recovery page."
            ),
        )
        return RegistrationResponse(email=email)

    await _send_required_email(
        email_sender,
        to=user.email,
        subject="Verify your AI UNIVERSE email",
        text=(
            "Verify your AI UNIVERSE account using this single-use token:\n\n"
            f"{verification_token}\n\n"
            "Open the verification page and paste the token. "
            "If you did not create this account, ignore this message."
        ),
    )

    return RegistrationResponse(
        email=user.email,
        verification_token=(
            verification_token
            if settings.expose_dev_tokens
            else None
        ),
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    client_ip = request.client.host if request.client else "unknown"
    throttle_key = f"{client_ip}:{str(payload.email).strip().lower()}"

    if not await throttle.begin_login(throttle_key):
        accounts.audit(
            db,
            None,
            "auth.login_throttled",
            request,
            {
                "email_domain": (
                    str(payload.email).rsplit("@", 1)[-1]
                )
            },
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed sign-in attempts. Try again later.",
            headers={
                "Retry-After": str(settings.login_window_seconds)
            },
        )

    try:
        user = await accounts.authenticate_user(
            db,
            str(payload.email),
            payload.password,
        )
    except HTTPException:
        accounts.audit(
            db,
            None,
            "auth.login_failed",
            request,
            {
                "email_domain": (
                    str(payload.email).rsplit("@", 1)[-1]
                )
            },
        )
        await db.commit()
        raise

    await throttle.clear_login(throttle_key)

    if user.email_verified_at is None:
        accounts.audit(
            db,
            user.id,
            "auth.login_blocked_unverified",
            request,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required.",
        )

    accounts.audit(db, user.id, "auth.login_succeeded", request)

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
    "/accept-invite",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
)
async def accept_invite(
    payload: AcceptInvitationRequest,
    request: Request,
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    client_ip = request.client.host if request.client else "unknown"
    allowed = await throttle.consume(
        f"invite-ip:{client_ip}",
        limit=settings.registration_ip_max_requests,
        window_seconds=settings.registration_ip_window_seconds,
    )

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many invitation attempts. Try again later.",
            headers={"Retry-After": "60"},
        )

    user = await invitations.accept_invitation(
        db,
        payload,
        request,
    )

    return accounts.serialize_user(user)


@router.post(
    "/password/forgot",
    response_model=TokenIssueResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    throttle: Throttle = Depends(get_throttle),
    email_sender: EmailSender = Depends(get_email_sender),
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    client_ip = request.client.host if request.client else "unknown"
    email = str(payload.email).strip().lower()

    allowed_ip = await throttle.consume(
        f"reset-ip:{client_ip}",
        limit=settings.throttle_ip_max_requests,
        window_seconds=settings.throttle_window_seconds,
    )
    allowed_account = await throttle.consume(
        f"reset:{client_ip}:{email}",
        limit=settings.password_reset_max_requests,
        window_seconds=settings.throttle_window_seconds,
    )

    if not allowed_ip or not allowed_account:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many password reset requests. Try again later.",
            headers={"Retry-After": str(settings.throttle_window_seconds)},
        )

    token = await accounts.request_password_reset(
        db,
        email,
        request,
    )
    await db.commit()

    if token:
        await _send_optional_email(
            email_sender,
            to=email,
            subject="Reset your AI UNIVERSE password",
            text=(
                "Use this single-use password reset token:\n\n"
                f"{token}\n\n"
                "The token expires in one hour. "
                "If you did not request this, ignore this message."
            ),
        )

    return TokenIssueResponse(
        dev_token=token if settings.expose_dev_tokens else None,
    )


@router.post("/password/reset")
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    client_ip = request.client.host if request.client else "unknown"
    token_fingerprint = hash_token(payload.token)[:16]

    allowed_ip = await throttle.consume(
        f"reset-complete-ip:{client_ip}",
        limit=settings.throttle_ip_max_requests,
        window_seconds=settings.throttle_window_seconds,
    )
    allowed_token = await throttle.consume(
        f"reset-complete:{client_ip}:{token_fingerprint}",
        limit=settings.password_reset_max_requests,
        window_seconds=settings.throttle_window_seconds,
    )

    if not allowed_ip or not allowed_token:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many password reset attempts. Try again later.",
            headers={"Retry-After": str(settings.throttle_window_seconds)},
        )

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
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    client_ip = request.client.host if request.client else "unknown"
    allowed = await throttle.consume(
        f"verify-ip:{client_ip}",
        limit=settings.registration_ip_max_requests,
        window_seconds=settings.registration_ip_window_seconds,
    )

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verification attempts. Try again later.",
            headers={"Retry-After": "60"},
        )

    user = await accounts.verify_email(db, payload.token, request)

    return {
        "status": "verified",
        "email": user.email,
    }


@router.post(
    "/email/resend",
    response_model=TokenIssueResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    throttle: Throttle = Depends(get_throttle),
    email_sender: EmailSender = Depends(get_email_sender),
    db: AsyncSession = Depends(get_db),
):
    enforce_trusted_origin(request)

    client_ip = request.client.host if request.client else "unknown"
    email = str(payload.email).strip().lower()

    allowed_ip = await throttle.consume(
        f"resend-ip:{client_ip}",
        limit=settings.throttle_ip_max_requests,
        window_seconds=settings.throttle_window_seconds,
    )
    allowed_account = await throttle.consume(
        f"resend:{client_ip}:{email}",
        limit=settings.email_resend_max_requests,
        window_seconds=settings.throttle_window_seconds,
    )

    if not allowed_ip or not allowed_account:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verification requests. Try again later.",
            headers={"Retry-After": str(settings.throttle_window_seconds)},
        )

    token = await accounts.request_email_verification(
        db,
        email,
        request,
    )
    await db.commit()

    if token:
        await _send_optional_email(
            email_sender,
            to=email,
            subject="Verify your AI UNIVERSE email",
            text=(
                "Use this single-use email verification token:\n\n"
                f"{token}\n\n"
                "If you did not request this, ignore this message."
            ),
        )

    return TokenIssueResponse(
        dev_token=token if settings.expose_dev_tokens else None,
    )
