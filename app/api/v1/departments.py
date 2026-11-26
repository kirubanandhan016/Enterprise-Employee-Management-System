"""Department management endpoints."""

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
from app.schemas.common import PaginatedResponse
from app.schemas.department import (
    DepartmentAssignEmployee,
    DepartmentAssignManager,
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
)
from app.services.department_service import DepartmentService
from app.utils.pagination import PaginationParams, total_pages_for

router = APIRouter(prefix="/departments", tags=["Departments"])


@router.post("", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(
    payload: DepartmentCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("departments:write")),
    db: AsyncSession = Depends(get_db),
) -> DepartmentResponse:
    """Create a new department."""
    meta = get_request_meta(request)
    dept = await DepartmentService(db).create_department(
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return DepartmentResponse.model_validate(dept)


@router.get("", response_model=PaginatedResponse[DepartmentResponse])
async def list_departments(
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="name"),
    sort_order: str = Query(default="asc", pattern=r"^(asc|desc)$"),
    pagination: PaginationParams = Depends(get_pagination),
    _: CurrentUserContext = Depends(require_permissions("departments:read")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[DepartmentResponse]:
    """List departments with filtering, sorting, and pagination."""
    items, total = await DepartmentService(db).list_departments(
        offset=pagination.offset,
        limit=pagination.limit,
        is_active=is_active,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(
        items=[DepartmentResponse.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )


@router.get("/{department_id}", response_model=DepartmentResponse)
async def get_department(
    department_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("departments:read")),
    db: AsyncSession = Depends(get_db),
) -> DepartmentResponse:
    """Fetch a department by ID."""
    dept = await DepartmentService(db).get_department(department_id)
    return DepartmentResponse.model_validate(dept)


@router.patch("/{department_id}", response_model=DepartmentResponse)
async def update_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("departments:write")),
    db: AsyncSession = Depends(get_db),
) -> DepartmentResponse:
    """Update department attributes."""
    meta = get_request_meta(request)
    dept = await DepartmentService(db).update_department(
        department_id=department_id,
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return DepartmentResponse.model_validate(dept)


@router.post("/{department_id}/manager", response_model=DepartmentResponse)
async def assign_department_manager(
    department_id: uuid.UUID,
    payload: DepartmentAssignManager,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("departments:write")),
    db: AsyncSession = Depends(get_db),
) -> DepartmentResponse:
    """Assign a manager to a department."""
    meta = get_request_meta(request)
    dept = await DepartmentService(db).assign_manager(
        department_id=department_id,
        manager_id=payload.manager_id,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return DepartmentResponse.model_validate(dept)


@router.post("/{department_id}/employees", response_model=DepartmentResponse)
async def assign_employee_to_department(
    department_id: uuid.UUID,
    payload: DepartmentAssignEmployee,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("departments:write")),
    db: AsyncSession = Depends(get_db),
) -> DepartmentResponse:
    """Assign an employee to a department."""
    meta = get_request_meta(request)
    dept = await DepartmentService(db).assign_employee(
        department_id=department_id,
        employee_id=payload.employee_id,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return DepartmentResponse.model_validate(dept)
