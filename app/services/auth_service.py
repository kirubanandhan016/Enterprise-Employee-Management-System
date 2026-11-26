"""Authentication service: registration, login, JWT rotation, logout, password reset."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.auth import PasswordResetToken, RefreshToken
from app.models.rbac import UserRole
from app.models.user import User
from app.repositories.user_repo import (
    PasswordResetRepository,
    RefreshTokenRepository,
    RoleRepository,
    UserRepository,
)
from app.schemas.auth import (
    PasswordResetRequestResponse,
    TokenResponse,
)
from app.services.audit_service import AuditService

logger = get_logger(__name__)


def extract_roles_and_permissions(user: User) -> tuple[list[str], list[str]]:
    """Return sorted unique role names and permission codes for a user."""
    roles = sorted({role.name for role in user.roles})
    permissions = sorted({perm.code for role in user.roles for perm in role.permissions})
    return roles, permissions


def _as_utc(dt: datetime) -> datetime:
    """Normalize naive SQLite datetimes to UTC for safe comparison."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class AuthService:
    """Handles authentication workflows and token lifecycle."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.roles = RoleRepository(session)
        self.refresh_tokens = RefreshTokenRepository(session)
        self.reset_tokens = PasswordResetRepository(session)
        self.audit = AuditService(session)

    async def register(
        self,
        *,
        email: str,
        password: str,
        full_name: str,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> User:
        normalized_email = email.lower().strip()
        if await self.users.get_by_email(normalized_email):
            raise ConflictError("An account with this email already exists")

        user = User(
            email=normalized_email,
            hashed_password=hash_password(password),
            full_name=full_name.strip(),
            is_active=True,
            is_verified=False,
        )
        self.session.add(user)
        await self.session.flush()

        default_role = await self.roles.get_by_name("employee")
        if default_role is not None:
            self.session.add(UserRole(user_id=user.id, role_id=default_role.id))
            await self.session.flush()

        await self.audit.log_action(
            user_id=user.id,
            action="auth.register",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()
        return await self.users.get_with_rbac(user.id)  # type: ignore[return-value]

    async def _issue_token_pair(
        self,
        user: User,
        *,
        token_family: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[TokenResponse, str]:
        roles, permissions = extract_roles_and_permissions(user)
        access_token = create_access_token(
            subject=str(user.id),
            roles=roles,
            permissions=permissions,
        )
        raw_refresh, jti, family, expires_at = create_refresh_token(
            subject=str(user.id),
            token_family=token_family,
        )
        record = RefreshToken(
            user_id=user.id,
            jti=jti,
            token_hash=hash_token(raw_refresh),
            token_family=family,
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent[:512] if user_agent else None,
        )
        self.session.add(record)
        await self.session.flush()
        return (
            TokenResponse(
                access_token=access_token,
                refresh_token=raw_refresh,
                expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            ),
            jti,
        )

    async def login(
        self,
        *,
        email: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> TokenResponse:
        user = await self.users.get_by_email(email.lower().strip())
        if user is None or not verify_password(password, user.hashed_password):
            await self.audit.log_action(
                user_id=user.id if user else None,
                action="auth.login_failed",
                resource_type="user",
                details={"email": email.lower().strip()},
                ip_address=ip_address,
                request_id=request_id,
            )
            await self.session.commit()
            raise UnauthorizedError("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedError("User account is deactivated")

        user.last_login_at = datetime.now(UTC)
        token_pair, _ = await self._issue_token_pair(
            user, ip_address=ip_address, user_agent=user_agent
        )
        await self.audit.log_action(
            user_id=user.id,
            action="auth.login",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
            request_id=request_id,
        )
        await self.session.commit()
        return token_pair

    async def refresh(
        self,
        *,
        refresh_token: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> TokenResponse:
        payload = decode_token(refresh_token, expected_type="refresh")
        jti = payload["jti"]
        stored = await self.refresh_tokens.get_by_jti(jti)
        now = datetime.now(UTC)

        if stored is None or stored.token_hash != hash_token(refresh_token):
            raise UnauthorizedError("Invalid refresh token")

        if stored.revoked_at is not None:
            # Refresh token reuse detected -> revoke entire token family
            await self.refresh_tokens.revoke_family(stored.token_family, now)
            await self.audit.log_action(
                user_id=stored.user_id,
                action="auth.refresh_token_reuse_detected",
                resource_type="refresh_token",
                resource_id=jti,
                ip_address=ip_address,
                request_id=request_id,
            )
            await self.session.commit()
            raise UnauthorizedError("Refresh token has been revoked")

        if _as_utc(stored.expires_at) <= now:
            raise UnauthorizedError("Refresh token has expired")

        user = await self.users.get_with_rbac(stored.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User account is inactive or missing")

        new_pair, new_jti = await self._issue_token_pair(
            user,
            token_family=stored.token_family,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        stored.revoked_at = now
        stored.replaced_by_jti = new_jti

        await self.audit.log_action(
            user_id=user.id,
            action="auth.refresh",
            resource_type="refresh_token",
            resource_id=new_jti,
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()
        return new_pair

    async def logout(
        self,
        *,
        user_id: uuid.UUID,
        refresh_token: str | None = None,
        revoke_all: bool = False,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> None:
        now = datetime.now(UTC)
        if revoke_all or not refresh_token:
            await self.refresh_tokens.revoke_all_for_user(user_id, now)
        else:
            payload = decode_token(refresh_token, expected_type="refresh")
            stored = await self.refresh_tokens.get_by_jti(payload["jti"])
            if stored and stored.user_id == user_id and stored.revoked_at is None:
                stored.revoked_at = now

        await self.audit.log_action(
            user_id=user_id,
            action="auth.logout",
            resource_type="user",
            resource_id=str(user_id),
            details={"revoke_all": revoke_all},
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()

    async def request_password_reset(
        self,
        *,
        email: str,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> PasswordResetRequestResponse:
        user = await self.users.get_by_email(email.lower().strip())
        raw_token: str | None = None

        if user and user.is_active:
            raw_token = generate_secure_token(32)
            expires_at = datetime.now(UTC) + timedelta(
                minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
            )
            reset_record = PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=expires_at,
            )
            self.session.add(reset_record)
            await self.audit.log_action(
                user_id=user.id,
                action="auth.password_reset_requested",
                resource_type="user",
                resource_id=str(user.id),
                ip_address=ip_address,
                request_id=request_id,
            )
            await self.session.commit()

            try:
                from app.tasks.email_tasks import send_email_task

                send_email_task.delay(
                    to_email=user.email,
                    subject="EEMS Password Reset Request",
                    body=(
                        f"Hello {user.full_name},\n\n"
                        f"Use the following password reset token within "
                        f"{settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes:\n\n"
                        f"{raw_token}\n"
                    ),
                )
            except Exception as exc:
                logger.warning("celery_dispatch_skipped", task="send_email_task", error=str(exc))

        return PasswordResetRequestResponse(
            message="If the email exists, password reset instructions have been sent.",
            reset_token=raw_token if not settings.is_production else None,
        )

    async def confirm_password_reset(
        self,
        *,
        token: str,
        new_password: str,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> None:
        record = await self.reset_tokens.get_by_hash(hash_token(token))
        now = datetime.now(UTC)
        if record is None or record.used_at is not None or _as_utc(record.expires_at) <= now:
            raise UnauthorizedError("Invalid or expired password reset token")

        user = await self.users.get_by_id(record.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User account is inactive or missing")

        user.hashed_password = hash_password(new_password)
        record.used_at = now
        await self.refresh_tokens.revoke_all_for_user(user.id, now)
        await self.audit.log_action(
            user_id=user.id,
            action="auth.password_reset_confirmed",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()

    async def change_password(
        self,
        *,
        user: User,
        current_password: str,
        new_password: str,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> None:
        if not verify_password(current_password, user.hashed_password):
            raise UnauthorizedError("Current password is incorrect")
        now = datetime.now(UTC)
        user.hashed_password = hash_password(new_password)
        await self.refresh_tokens.revoke_all_for_user(user.id, now)
        await self.audit.log_action(
            user_id=user.id,
            action="auth.password_changed",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()
