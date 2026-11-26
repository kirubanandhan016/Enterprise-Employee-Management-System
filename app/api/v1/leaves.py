"""Leave management endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUserContext,
    get_pagination,
    get_request_meta,
    require_any_permission,
    require_permissions,
)
from app.core.exceptions import BusinessValidationError, ForbiddenError
from app.db.session import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.leave import (
    LeaveBalanceResponse,
    LeaveBalanceUpsert,
    LeaveDecisionRequest,
    LeaveRequestCreate,
    LeaveRequestResponse,
    LeaveStatus,
    LeaveType,
)
from app.services.leave_service import LeaveService
from app.utils.pagination import PaginationParams, total_pages_for

router = APIRouter(prefix="/leaves", tags=["Leave Management"])


@router.put("/balances", response_model=LeaveBalanceResponse)
async def upsert_leave_balance(
    payload: LeaveBalanceUpsert,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("leaves:write")),
    db: AsyncSession = Depends(get_db),
) -> LeaveBalanceResponse:
    """Allocate or update an employee's leave balance."""
    meta = get_request_meta(request)
    balance = await LeaveService(db).upsert_balance(
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return LeaveBalanceResponse.model_validate(balance)


@router.get("/balances", response_model=list[LeaveBalanceResponse])
async def get_leave_balances(
    employee_id: uuid.UUID | None = Query(default=None),
    year: int | None = Query(default=None, ge=2020, le=2100),
    ctx: CurrentUserContext = Depends(require_any_permission("leaves:read", "leaves:read_self")),
    db: AsyncSession = Depends(get_db),
) -> list[LeaveBalanceResponse]:
    """Retrieve leave balances for the current employee or a target employee."""
    target_emp_id = employee_id or ctx.employee_id
    if target_emp_id is None:
        raise BusinessValidationError("User does not have an employee profile")
    if target_emp_id != ctx.employee_id and not ctx.has_permission("leaves:read"):
        raise ForbiddenError("You can only view your own leave balances")

    balances = await LeaveService(db).get_employee_balances(target_emp_id, year)
    return [LeaveBalanceResponse.model_validate(b) for b in balances]


@router.post("/requests", response_model=LeaveRequestResponse, status_code=status.HTTP_201_CREATED)
async def apply_for_leave(
    payload: LeaveRequestCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_any_permission("leaves:write_self", "leaves:write")),
    db: AsyncSession = Depends(get_db),
) -> LeaveRequestResponse:
    """Submit a new leave request."""
    target_emp_id = payload.employee_id or ctx.employee_id
    if target_emp_id is None:
        raise BusinessValidationError("User does not have an employee profile")
    if target_emp_id != ctx.employee_id and not ctx.has_permission("leaves:write"):
        raise ForbiddenError("You can only apply for leave for yourself")

    meta = get_request_meta(request)
    leave_req = await LeaveService(db).apply_leave(
        employee_id=target_emp_id,
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return LeaveRequestResponse.model_validate(leave_req)


@router.get("/requests", response_model=PaginatedResponse[LeaveRequestResponse])
async def list_leave_requests(
    employee_id: uuid.UUID | None = Query(default=None),
    leave_status: LeaveStatus | None = Query(default=None, alias="status"),
    leave_type: LeaveType | None = Query(default=None),
    year: int | None = Query(default=None, ge=2020, le=2100),
    pagination: PaginationParams = Depends(get_pagination),
    ctx: CurrentUserContext = Depends(require_any_permission("leaves:read", "leaves:read_self")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[LeaveRequestResponse]:
    """List leave requests with filters and pagination."""
    if not ctx.has_permission("leaves:read"):
        if ctx.employee_id is None:
            return PaginatedResponse(
                items=[],
                total=0,
                page=pagination.page,
                page_size=pagination.page_size,
                total_pages=0,
            )
        employee_id = ctx.employee_id

    items, total = await LeaveService(db).list_requests(
        offset=pagination.offset,
        limit=pagination.limit,
        employee_id=employee_id,
        status=leave_status,
        leave_type=leave_type,
        year=year,
    )
    return PaginatedResponse(
        items=[LeaveRequestResponse.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )


@router.get("/requests/{leave_request_id}", response_model=LeaveRequestResponse)
async def get_leave_request(
    leave_request_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(require_any_permission("leaves:read", "leaves:read_self")),
    db: AsyncSession = Depends(get_db),
) -> LeaveRequestResponse:
    """Get leave request details."""
    leave_req = await LeaveService(db).get_leave_request(leave_request_id)
    if not ctx.has_permission("leaves:read") and leave_req.employee_id != ctx.employee_id:
        raise ForbiddenError("You can only view your own leave requests")
    return LeaveRequestResponse.model_validate(leave_req)


@router.post("/requests/{leave_request_id}/approve", response_model=LeaveRequestResponse)
async def approve_leave_request(
    leave_request_id: uuid.UUID,
    payload: LeaveDecisionRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("leaves:approve")),
    db: AsyncSession = Depends(get_db),
) -> LeaveRequestResponse:
    """Approve a pending leave request and notify the employee."""
    meta = get_request_meta(request)
    leave_req = await LeaveService(db).review_leave(
        request_id_pk=leave_request_id,
        decision="approved",
        comments=payload.comments,
        reviewer_employee_id=ctx.employee_id,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return LeaveRequestResponse.model_validate(leave_req)


@router.post("/requests/{leave_request_id}/reject", response_model=LeaveRequestResponse)
async def reject_leave_request(
    leave_request_id: uuid.UUID,
    payload: LeaveDecisionRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("leaves:approve")),
    db: AsyncSession = Depends(get_db),
) -> LeaveRequestResponse:
    """Reject a pending leave request and restore pending leave balance."""
    meta = get_request_meta(request)
    leave_req = await LeaveService(db).review_leave(
        request_id_pk=leave_request_id,
        decision="rejected",
        comments=payload.comments,
        reviewer_employee_id=ctx.employee_id,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return LeaveRequestResponse.model_validate(leave_req)


@router.post("/requests/{leave_request_id}/cancel", response_model=LeaveRequestResponse)
async def cancel_leave_request(
    leave_request_id: uuid.UUID,
    request: Request,
    ctx: CurrentUserContext = Depends(require_any_permission("leaves:write_self", "leaves:write")),
    db: AsyncSession = Depends(get_db),
) -> LeaveRequestResponse:
    """Cancel a pending leave request."""
    meta = get_request_meta(request)
    leave_req = await LeaveService(db).cancel_leave(
        leave_request_id=leave_request_id,
        actor_employee_id=ctx.employee_id,
        actor_id=ctx.user.id,
        can_manage_any=ctx.has_permission("leaves:write"),
        request_id=meta.request_id,
    )
    return LeaveRequestResponse.model_validate(leave_req)
