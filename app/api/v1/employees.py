"""Employee CRUD, search, and document management endpoints."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUserContext,
    get_current_context,
    get_pagination,
    get_request_meta,
    require_any_permission,
    require_permissions,
)
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.employee import (
    DocumentType,
    EmployeeCreate,
    EmployeeDocumentResponse,
    EmployeeResponse,
    EmployeeStatus,
    EmployeeUpdate,
    EmploymentType,
)
from app.services.employee_service import EmployeeService
from app.utils.pagination import PaginationParams, total_pages_for

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.post("", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
async def create_employee(
    payload: EmployeeCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("employees:write")),
    db: AsyncSession = Depends(get_db),
) -> EmployeeResponse:
    """Create a new employee profile and linked user account."""
    meta = get_request_meta(request)
    emp = await EmployeeService(db).create_employee(
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return EmployeeResponse.model_validate(emp)


@router.get("", response_model=PaginatedResponse[EmployeeResponse])
async def list_employees(
    search: str | None = Query(default=None, description="Search by name, email, code, or title"),
    department_id: uuid.UUID | None = Query(default=None),
    manager_id: uuid.UUID | None = Query(default=None),
    employee_status: EmployeeStatus | None = Query(default=None, alias="status"),
    employment_type: EmploymentType | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc", pattern=r"^(asc|desc)$"),
    pagination: PaginationParams = Depends(get_pagination),
    ctx: CurrentUserContext = Depends(
        require_any_permission("employees:read", "employees:read_self")
    ),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[EmployeeResponse]:
    """List employees with search, filtering, sorting, and pagination."""
    service = EmployeeService(db)
    if not ctx.has_permission("employees:read"):
        if ctx.employee_id is None:
            return PaginatedResponse(
                items=[],
                total=0,
                page=pagination.page,
                page_size=pagination.page_size,
                total_pages=0,
            )
        own = await service.get_employee(ctx.employee_id)
        return PaginatedResponse(
            items=[EmployeeResponse.model_validate(own)],
            total=1,
            page=1,
            page_size=pagination.page_size,
            total_pages=1,
        )

    items, total = await service.list_employees(
        offset=pagination.offset,
        limit=pagination.limit,
        search=search,
        department_id=department_id,
        manager_id=manager_id,
        status=employee_status,
        employment_type=employment_type,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(
        items=[EmployeeResponse.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )


@router.get("/me", response_model=EmployeeResponse)
async def get_my_employee_profile(
    ctx: CurrentUserContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
) -> EmployeeResponse:
    """Return the employee profile associated with the authenticated user."""
    emp = await EmployeeService(db).get_by_user_id(ctx.user.id)
    return EmployeeResponse.model_validate(emp)


@router.get("/{employee_id}", response_model=EmployeeResponse)
async def get_employee(
    employee_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(
        require_any_permission("employees:read", "employees:read_self")
    ),
    db: AsyncSession = Depends(get_db),
) -> EmployeeResponse:
    """Retrieve an employee profile by ID."""
    if not ctx.has_permission("employees:read") and ctx.employee_id != employee_id:
        raise ForbiddenError("You are only permitted to view your own employee profile")
    emp = await EmployeeService(db).get_employee(employee_id)
    return EmployeeResponse.model_validate(emp)


@router.patch("/{employee_id}", response_model=EmployeeResponse)
async def update_employee(
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("employees:write")),
    db: AsyncSession = Depends(get_db),
) -> EmployeeResponse:
    """Update employee details."""
    meta = get_request_meta(request)
    emp = await EmployeeService(db).update_employee(
        employee_id=employee_id,
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return EmployeeResponse.model_validate(emp)


@router.delete("/{employee_id}", response_model=MessageResponse)
async def deactivate_employee(
    employee_id: uuid.UUID,
    request: Request,
    hard: bool = Query(default=False, description="Permanently delete employee (super_admin only)"),
    ctx: CurrentUserContext = Depends(require_permissions("employees:delete")),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Deactivate (soft-delete) or permanently delete an employee."""
    if hard and not ctx.has_role("super_admin"):
        raise ForbiddenError("Permanent employee deletion requires super_admin role")

    meta = get_request_meta(request)
    await EmployeeService(db).deactivate_employee(
        employee_id=employee_id,
        actor_id=ctx.user.id,
        hard_delete=hard,
        request_id=meta.request_id,
    )
    action_word = "deleted" if hard else "deactivated"
    return MessageResponse(message=f"Employee {action_word} successfully")


@router.post(
    "/{employee_id}/documents",
    response_model=EmployeeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_employee_document(
    employee_id: uuid.UUID,
    request: Request,
    title: str = Form(..., min_length=2, max_length=150),
    document_type: DocumentType = Form(default="other"),
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(
        require_any_permission("employees:write", "employees:read_self")
    ),
    db: AsyncSession = Depends(get_db),
) -> EmployeeDocumentResponse:
    """Upload a document attached to an employee profile."""
    if not ctx.has_permission("employees:write") and ctx.employee_id != employee_id:
        raise ForbiddenError("You can only upload documents to your own employee profile")

    meta = get_request_meta(request)
    content = await file.read()
    doc = await EmployeeService(db).upload_document(
        employee_id=employee_id,
        title=title,
        document_type=document_type,
        filename=file.filename or "document.pdf",
        content_type=file.content_type or "application/octet-stream",
        content=content,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return EmployeeDocumentResponse.model_validate(doc)


@router.get("/{employee_id}/documents", response_model=list[EmployeeDocumentResponse])
async def list_employee_documents(
    employee_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(
        require_any_permission("employees:read", "employees:read_self")
    ),
    db: AsyncSession = Depends(get_db),
) -> list[EmployeeDocumentResponse]:
    """List documents associated with an employee."""
    if not ctx.has_permission("employees:read") and ctx.employee_id != employee_id:
        raise ForbiddenError("You can only view documents on your own employee profile")
    docs = await EmployeeService(db).list_documents(employee_id)
    return [EmployeeDocumentResponse.model_validate(doc) for doc in docs]


@router.delete("/{employee_id}/documents/{document_id}", response_model=MessageResponse)
async def delete_employee_document(
    employee_id: uuid.UUID,
    document_id: uuid.UUID,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("employees:write")),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Delete an employee document."""
    meta = get_request_meta(request)
    await EmployeeService(db).delete_document(
        employee_id=employee_id,
        document_id=document_id,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return MessageResponse(message="Document deleted successfully")
