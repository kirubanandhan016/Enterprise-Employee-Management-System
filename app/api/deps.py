"""FastAPI dependencies for authentication, RBAC authorization, and pagination."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.services.auth_service import extract_roles_and_permissions
from app.utils.pagination import PaginationParams

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class CurrentUserContext:
    """Authenticated user paired with resolved RBAC roles and permissions."""

    user: User
    roles: set[str]
    permissions: set[str]

    @property
    def employee_id(self) -> uuid.UUID | None:
        return self.user.employee.id if self.user.employee else None

    def has_permission(self, code: str) -> bool:
        return self.user.is_superuser or code in self.permissions

    def has_role(self, role_name: str) -> bool:
        return self.user.is_superuser or role_name in self.roles


@dataclass
class RequestMeta:
    """Metadata extracted from the incoming HTTP request."""

    ip_address: str | None
    user_agent: str | None
    request_id: str | None


def get_request_meta(request: Request) -> RequestMeta:
    """Extract client IP, user-agent, and request ID from FastAPI request."""
    return RequestMeta(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


def get_pagination(
    page: int = Query(1, ge=1, description="1-based page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
) -> PaginationParams:
    """Reusable pagination query parameters."""
    return PaginationParams(page=page, page_size=page_size)


async def get_current_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserContext:
    """Validate Bearer JWT access token and load active user + RBAC context."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication credentials were not provided")

    payload = decode_token(credentials.credentials, expected_type="access")
    try:
        user_id = uuid.UUID(payload["sub"])
    except (ValueError, KeyError) as exc:
        raise UnauthorizedError("Invalid token subject") from exc

    user = await UserRepository(db).get_with_rbac(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is inactive or does not exist")

    roles, permissions = extract_roles_and_permissions(user)
    return CurrentUserContext(user=user, roles=set(roles), permissions=set(permissions))


def require_permissions(*required: str) -> Callable[..., CurrentUserContext]:
    """Require that the authenticated user possesses ALL listed permissions."""

    async def dependency(
        ctx: CurrentUserContext = Depends(get_current_context),
    ) -> CurrentUserContext:
        if ctx.user.is_superuser:
            return ctx
        missing = [perm for perm in required if perm not in ctx.permissions]
        if missing:
            raise ForbiddenError(f"Missing required permissions: {', '.join(missing)}")
        return ctx

    return dependency


def require_any_permission(*options: str) -> Callable[..., CurrentUserContext]:
    """Require that the authenticated user possesses AT LEAST ONE listed permission."""

    async def dependency(
        ctx: CurrentUserContext = Depends(get_current_context),
    ) -> CurrentUserContext:
        if ctx.user.is_superuser or any(perm in ctx.permissions for perm in options):
            return ctx
        raise ForbiddenError(f"Requires one of permissions: {', '.join(options)}")

    return dependency


def require_roles(*allowed_roles: str) -> Callable[..., CurrentUserContext]:
    """Require that the authenticated user holds at least one of the allowed roles."""

    async def dependency(
        ctx: CurrentUserContext = Depends(get_current_context),
    ) -> CurrentUserContext:
        if ctx.user.is_superuser or any(role in ctx.roles for role in allowed_roles):
            return ctx
        raise ForbiddenError(f"Requires one of roles: {', '.join(allowed_roles)}")

    return dependency
