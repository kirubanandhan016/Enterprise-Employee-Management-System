"""Authentication and account management endpoints."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserContext, get_current_context, get_request_meta
from app.db.session import get_db
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserMeResponse,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService, extract_roles_and_permissions

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserMeResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> UserMeResponse:
    """Register a new user account with the default employee role."""
    meta = get_request_meta(request)
    user = await AuthService(db).register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        ip_address=meta.ip_address,
        request_id=meta.request_id,
    )
    roles, permissions = extract_roles_and_permissions(user)
    return UserMeResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        is_superuser=user.is_superuser,
        last_login_at=user.last_login_at,
        roles=roles,
        permissions=permissions,
        employee_id=user.employee.id if user.employee else None,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticate user credentials and issue JWT access and refresh tokens."""
    meta = get_request_meta(request)
    return await AuthService(db).login(
        email=payload.email,
        password=payload.password,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        request_id=meta.request_id,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    payload: RefreshTokenRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Rotate a valid refresh token and issue a fresh token pair."""
    meta = get_request_meta(request)
    return await AuthService(db).refresh(
        refresh_token=payload.refresh_token,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
        request_id=meta.request_id,
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    payload: LogoutRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Revoke current refresh token or all active sessions for the authenticated user."""
    meta = get_request_meta(request)
    await AuthService(db).logout(
        user_id=ctx.user.id,
        refresh_token=payload.refresh_token,
        revoke_all=payload.revoke_all,
        ip_address=meta.ip_address,
        request_id=meta.request_id,
    )
    return MessageResponse(message="Logged out successfully")


@router.post("/password-reset/request", response_model=PasswordResetRequestResponse)
async def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> PasswordResetRequestResponse:
    """Initiate a password reset workflow."""
    meta = get_request_meta(request)
    return await AuthService(db).request_password_reset(
        email=payload.email,
        ip_address=meta.ip_address,
        request_id=meta.request_id,
    )


@router.post("/password-reset/confirm", response_model=MessageResponse)
async def confirm_password_reset(
    payload: PasswordResetConfirm,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Complete password reset using a valid single-use token."""
    meta = get_request_meta(request)
    await AuthService(db).confirm_password_reset(
        token=payload.token,
        new_password=payload.new_password,
        ip_address=meta.ip_address,
        request_id=meta.request_id,
    )
    return MessageResponse(message="Password has been reset successfully")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Change password for the currently authenticated user."""
    meta = get_request_meta(request)
    await AuthService(db).change_password(
        user=ctx.user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=meta.ip_address,
        request_id=meta.request_id,
    )
    return MessageResponse(message="Password updated successfully")


@router.get("/me", response_model=UserMeResponse)
async def get_me(ctx: CurrentUserContext = Depends(get_current_context)) -> UserMeResponse:
    """Return the authenticated user's profile, roles, and permissions."""
    return UserMeResponse(
        id=ctx.user.id,
        email=ctx.user.email,
        full_name=ctx.user.full_name,
        is_active=ctx.user.is_active,
        is_verified=ctx.user.is_verified,
        is_superuser=ctx.user.is_superuser,
        last_login_at=ctx.user.last_login_at,
        roles=sorted(ctx.roles),
        permissions=sorted(ctx.permissions),
        employee_id=ctx.employee_id,
    )
