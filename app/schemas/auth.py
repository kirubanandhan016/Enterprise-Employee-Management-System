"""Authentication and user account schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMBaseSchema


class RegisterRequest(BaseModel):
    """Public user registration payload."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)


class LoginRequest(BaseModel):
    """Email and password login credentials."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """JWT access and refresh token pair."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation payload."""

    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    """Logout payload revoking the provided refresh token (or all tokens)."""

    refresh_token: str | None = None
    revoke_all: bool = False


class PasswordResetRequest(BaseModel):
    """Request a password reset token for an account email."""

    email: EmailStr


class PasswordResetRequestResponse(BaseModel):
    """Response after initiating password reset (never leaks token in production)."""

    message: str
    reset_token: str | None = None


class PasswordResetConfirm(BaseModel):
    """Confirm password reset using single-use reset token."""

    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    """Authenticated password update payload."""

    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class UserMeResponse(ORMBaseSchema):
    """Authenticated user profile with roles and permissions."""

    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool
    is_verified: bool
    is_superuser: bool
    last_login_at: datetime | None
    roles: list[str]
    permissions: list[str]
    employee_id: uuid.UUID | None = None
