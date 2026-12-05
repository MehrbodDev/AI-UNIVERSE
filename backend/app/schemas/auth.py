"""Authentication, account, and session API schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.auth.eligibility import require_adult
from app.auth.passwords import validate_password_strength


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=256)
    display_name: str | None = Field(default=None, max_length=120)
    date_of_birth: date
    accept_terms: bool
    age_attestation: bool

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("display_name")
    @classmethod
    def normalize_display_name(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    @field_validator("date_of_birth")
    @classmethod
    def validate_age(cls, value: date) -> date:
        require_adult(value)
        return value

    @model_validator(mode="after")
    def validate_consents(self) -> RegisterRequest:
        if not self.accept_terms:
            raise ValueError("Terms of service must be accepted.")

        if not self.age_attestation:
            raise ValueError(
                "You must confirm that you are 18 or older."
            )

        return self


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserPublic(BaseModel):
    email: EmailStr
    display_name: str | None
    role: str
    email_verified: bool
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserPublic
    csrf_token: str


class RegistrationResponse(BaseModel):
    status: Literal["verification_required"] = "verification_required"
    email: EmailStr
    verification_token: str | None = None


class ResendVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class InvitationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    role: Literal["user", "admin"] = "user"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class InvitationPublic(BaseModel):
    id: str
    email: EmailStr
    role: str
    created_at: datetime
    expires_at: datetime
    used_at: datetime | None
    revoked_at: datetime | None


class InvitationCreatedResponse(InvitationPublic):
    dev_token: str | None = None


class InvitationListResponse(BaseModel):
    invitations: list[InvitationPublic]
    total: int


class AcceptInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=256)
    password: str = Field(min_length=8, max_length=256)
    display_name: str | None = Field(default=None, max_length=120)
    date_of_birth: date
    accept_terms: bool
    age_attestation: bool

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("display_name")
    @classmethod
    def normalize_display_name(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    @field_validator("date_of_birth")
    @classmethod
    def validate_age(cls, value: date) -> date:
        require_adult(value)
        return value

    @model_validator(mode="after")
    def validate_consents(self) -> AcceptInvitationRequest:
        if not self.accept_terms:
            raise ValueError("Terms of service must be accepted.")

        if not self.age_attestation:
            raise ValueError(
                "You must confirm that you are 18 or older."
            )

        return self


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)


class VerifyEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=256)


class TokenIssueResponse(BaseModel):
    status: Literal["accepted"] = "accepted"
    dev_token: str | None = None


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=120)

    @field_validator("display_name")
    @classmethod
    def normalize_display_name(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)


class AccountDeleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=1, max_length=256)
    confirm: Literal[True]


class PreferencesUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Literal["dark", "light", "system"] | None = None
    language: str | None = Field(default=None, max_length=10)
    store_history: bool | None = None
    retention_days: int | None = Field(default=None, ge=1, le=3650)
    reduce_motion: bool | None = None


class PreferencesPublic(BaseModel):
    theme: str
    language: str
    store_history: bool
    retention_days: int
    reduce_motion: bool


class SessionPublic(BaseModel):
    id: str
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    ip_address: str | None
    user_agent: str | None
    current: bool = False
