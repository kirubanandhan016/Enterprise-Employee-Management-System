"""Attendance tracking endpoints."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUserContext,
    get_pagination,
    get_request_meta,
    require_any_permission,
)
from app.core.exceptions import BusinessValidationError, ForbiddenError
from app.db.session import get_db
from app.schemas.attendance import (
    AttendanceResponse,
    AttendanceStatus,
    CheckInRequest,
    CheckOutRequest,
)
from app.schemas.common import PaginatedResponse
from app.services.attendance_service import AttendanceService
from app.utils.pagination import PaginationParams, total_pages_for

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.post("/check-in", response_model=AttendanceResponse, status_code=status.HTTP_201_CREATED)
async def check_in(
    payload: CheckInRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(
        require_any_permission("attendance:write_self", "attendance:write")
    ),
    db: AsyncSession = Depends(get_db),
) -> AttendanceResponse:
    """Record daily check-in for the authenticated employee or a specified employee."""
    target_emp_id = payload.employee_id or ctx.employee_id
    if target_emp_id is None:
        raise BusinessValidationError("User does not have an employee profile")
    if target_emp_id != ctx.employee_id and not ctx.has_permission("attendance:write"):
        raise ForbiddenError("You can only check in for yourself")

    meta = get_request_meta(request)
    record = await AttendanceService(db).check_in(
        employee_id=target_emp_id,
        work_date=payload.work_date,
        status=payload.status,
        notes=payload.notes,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return AttendanceResponse.model_validate(record)


@router.post("/check-out", response_model=AttendanceResponse)
async def check_out(
    payload: CheckOutRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(
        require_any_permission("attendance:write_self", "attendance:write")
    ),
    db: AsyncSession = Depends(get_db),
) -> AttendanceResponse:
    """Record daily check-out and compute working hours."""
    target_emp_id = payload.employee_id or ctx.employee_id
    if target_emp_id is None:
        raise BusinessValidationError("User does not have an employee profile")
    if target_emp_id != ctx.employee_id and not ctx.has_permission("attendance:write"):
        raise ForbiddenError("You can only check out for yourself")

    meta = get_request_meta(request)
    record = await AttendanceService(db).check_out(
        employee_id=target_emp_id,
        work_date=payload.work_date,
        notes=payload.notes,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return AttendanceResponse.model_validate(record)


@router.get("", response_model=PaginatedResponse[AttendanceResponse])
async def list_attendance(
    employee_id: uuid.UUID | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    attendance_status: AttendanceStatus | None = Query(default=None, alias="status"),
    pagination: PaginationParams = Depends(get_pagination),
    ctx: CurrentUserContext = Depends(
        require_any_permission("attendance:read", "attendance:read_self")
    ),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AttendanceResponse]:
    """Retrieve attendance history with optional employee and date-range filters."""
    if not ctx.has_permission("attendance:read"):
        if ctx.employee_id is None:
            return PaginatedResponse(
                items=[],
                total=0,
                page=pagination.page,
                page_size=pagination.page_size,
                total_pages=0,
            )
        employee_id = ctx.employee_id

    items, total = await AttendanceService(db).list_attendance(
        offset=pagination.offset,
        limit=pagination.limit,
        employee_id=employee_id,
        start_date=start_date,
        end_date=end_date,
        status=attendance_status,
    )
    return PaginatedResponse(
        items=[AttendanceResponse.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )
