"""Admin RBAC and audit log endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUserContext,
    get_pagination,
    get_request_meta,
    require_permissions,
)
from app.db.session import get_db
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.rbac import (
    AssignUserRolesRequest,
    PermissionResponse,
    RoleCreate,
    RoleResponse,
    RoleUpdate,
    UserWithRolesResponse,
)
from app.schemas.report import AuditLogResponse
from app.services.rbac_service import RBACService
from app.services.report_service import ReportService
from app.utils.pagination import PaginationParams, total_pages_for

router = APIRouter(prefix="/admin", tags=["Admin & RBAC"])


@router.get("/roles", response_model=list[RoleResponse])
async def list_roles(
    _: CurrentUserContext = Depends(require_permissions("admin:rbac")),
    db: AsyncSession = Depends(get_db),
) -> list[RoleResponse]:
    """List all RBAC roles with their assigned permissions."""
    roles = await RBACService(db).list_roles()
    return [RoleResponse.model_validate(role) for role in roles]


@router.post("/roles", response_model=RoleResponse, status_code=status.HTTP_201_CREATED)
async def create_role(
    payload: RoleCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("admin:rbac")),
    db: AsyncSession = Depends(get_db),
) -> RoleResponse:
    """Create a custom RBAC role."""
    meta = get_request_meta(request)
    role = await RBACService(db).create_role(
        name=payload.name,
        description=payload.description,
        permission_codes=payload.permission_codes,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return RoleResponse.model_validate(role)


@router.patch("/roles/{role_id}", response_model=RoleResponse)
async def update_role(
    role_id: uuid.UUID,
    payload: RoleUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("admin:rbac")),
    db: AsyncSession = Depends(get_db),
) -> RoleResponse:
    """Update a role's description or permissions."""
    meta = get_request_meta(request)
    role = await RBACService(db).update_role(
        role_id=role_id,
        description=payload.description,
        permission_codes=payload.permission_codes,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return RoleResponse.model_validate(role)


@router.delete("/roles/{role_id}", response_model=MessageResponse)
async def delete_role(
    role_id: uuid.UUID,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("admin:rbac")),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Delete a non-system custom role."""
    meta = get_request_meta(request)
    await RBACService(db).delete_role(
        role_id=role_id,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return MessageResponse(message="Role deleted successfully")


@router.get("/permissions", response_model=list[PermissionResponse])
async def list_permissions(
    _: CurrentUserContext = Depends(require_permissions("admin:rbac")),
    db: AsyncSession = Depends(get_db),
) -> list[PermissionResponse]:
    """List all defined system permissions."""
    perms = await RBACService(db).list_permissions()
    return [PermissionResponse.model_validate(p) for p in perms]


@router.get("/users", response_model=PaginatedResponse[UserWithRolesResponse])
async def list_users(
    pagination: PaginationParams = Depends(get_pagination),
    _: CurrentUserContext = Depends(require_permissions("admin:rbac")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[UserWithRolesResponse]:
    """List all system users and their assigned roles."""
    users, total = await RBACService(db).list_users(pagination.offset, pagination.limit)
    items = [
        UserWithRolesResponse(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            is_active=u.is_active,
            roles=sorted(r.name for r in u.roles),
        )
        for u in users
    ]
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )


@router.put("/users/{user_id}/roles", response_model=UserWithRolesResponse)
async def assign_user_roles(
    user_id: uuid.UUID,
    payload: AssignUserRolesRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("admin:rbac")),
    db: AsyncSession = Depends(get_db),
) -> UserWithRolesResponse:
    """Assign roles to a user."""
    meta = get_request_meta(request)
    user = await RBACService(db).assign_user_roles(
        target_user_id=user_id,
        role_names=payload.role_names,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return UserWithRolesResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        roles=sorted(r.name for r in user.roles),
    )


@router.patch("/users/{user_id}/status", response_model=UserWithRolesResponse)
async def update_user_status(
    user_id: uuid.UUID,
    request: Request,
    is_active: bool = Query(...),
    ctx: CurrentUserContext = Depends(require_permissions("admin:rbac")),
    db: AsyncSession = Depends(get_db),
) -> UserWithRolesResponse:
    """Activate or deactivate a user account."""
    meta = get_request_meta(request)
    user = await RBACService(db).set_user_active(
        target_user_id=user_id,
        is_active=is_active,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return UserWithRolesResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        roles=sorted(r.name for r in user.roles),
    )


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogResponse])
async def list_audit_logs(
    user_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    pagination: PaginationParams = Depends(get_pagination),
    _: CurrentUserContext = Depends(require_permissions("admin:audit")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AuditLogResponse]:
    """Query system audit trail logs."""
    items, total = await ReportService(db).list_audit_logs(
        offset=pagination.offset,
        limit=pagination.limit,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
    )
    return PaginatedResponse(
        items=[AuditLogResponse.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )
