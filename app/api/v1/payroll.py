"""Payroll management endpoints with strict RBAC protection."""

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
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.payroll import (
    PaymentStatus,
    PayrollBatchGenerateRequest,
    SalaryRecordCreate,
    SalaryRecordResponse,
    SalaryRecordStatusUpdate,
    SalaryStructureResponse,
    SalaryStructureUpsert,
)
from app.services.payroll_service import PayrollService
from app.utils.pagination import PaginationParams, total_pages_for

router = APIRouter(prefix="/payroll", tags=["Payroll"])


@router.put("/structures", response_model=SalaryStructureResponse)
async def upsert_salary_structure(
    payload: SalaryStructureUpsert,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("payroll:write")),
    db: AsyncSession = Depends(get_db),
) -> SalaryStructureResponse:
    """Create or update an employee's salary structure (HR Admin / Super Admin)."""
    meta = get_request_meta(request)
    structure = await PayrollService(db).upsert_salary_structure(
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return SalaryStructureResponse.model_validate(structure)


@router.get("/structures/{employee_id}", response_model=SalaryStructureResponse)
async def get_salary_structure(
    employee_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(require_any_permission("payroll:read", "payroll:read_self")),
    db: AsyncSession = Depends(get_db),
) -> SalaryStructureResponse:
    """Fetch salary structure for an employee (HR/Admin or self)."""
    if not ctx.has_permission("payroll:read") and ctx.employee_id != employee_id:
        raise ForbiddenError("You are not authorized to view another employee's salary structure")
    structure = await PayrollService(db).get_salary_structure(employee_id)
    return SalaryStructureResponse.model_validate(structure)


@router.post("/records", response_model=SalaryRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_salary_record(
    payload: SalaryRecordCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("payroll:write")),
    db: AsyncSession = Depends(get_db),
) -> SalaryRecordResponse:
    """Generate a single employee's monthly payroll record."""
    meta = get_request_meta(request)
    record = await PayrollService(db).create_salary_record(
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return SalaryRecordResponse.model_validate(record)


@router.post("/generate")
async def generate_monthly_payroll(
    payload: PayrollBatchGenerateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("payroll:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Generate monthly payroll records in batch (synchronously or via Celery worker)."""
    if payload.run_async:
        from app.tasks.payroll_tasks import generate_monthly_payroll_task

        task = generate_monthly_payroll_task.delay(
            pay_year=payload.pay_year,
            pay_month=payload.pay_month,
            department_id=str(payload.department_id) if payload.department_id else None,
            actor_id=str(ctx.user.id),
        )
        return {
            "status": "queued",
            "task_id": task.id,
            "pay_year": payload.pay_year,
            "pay_month": payload.pay_month,
        }

    meta = get_request_meta(request)
    records = await PayrollService(db).generate_monthly_payroll(
        pay_year=payload.pay_year,
        pay_month=payload.pay_month,
        department_id=payload.department_id,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return {
        "status": "completed",
        "generated_count": len(records),
        "records": [SalaryRecordResponse.model_validate(r) for r in records],
    }


@router.get("/records", response_model=PaginatedResponse[SalaryRecordResponse])
async def list_salary_records(
    employee_id: uuid.UUID | None = Query(default=None),
    pay_year: int | None = Query(default=None, ge=2020, le=2100),
    pay_month: int | None = Query(default=None, ge=1, le=12),
    payment_status: PaymentStatus | None = Query(default=None),
    pagination: PaginationParams = Depends(get_pagination),
    ctx: CurrentUserContext = Depends(require_any_permission("payroll:read", "payroll:read_self")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[SalaryRecordResponse]:
    """List monthly salary records (scoped to own records unless user has payroll:read)."""
    if not ctx.has_permission("payroll:read"):
        if ctx.employee_id is None:
            return PaginatedResponse(
                items=[],
                total=0,
                page=pagination.page,
                page_size=pagination.page_size,
                total_pages=0,
            )
        if employee_id is not None and employee_id != ctx.employee_id:
            raise ForbiddenError("You are not authorized to view another employee's payroll")
        employee_id = ctx.employee_id

    items, total = await PayrollService(db).list_salary_records(
        offset=pagination.offset,
        limit=pagination.limit,
        employee_id=employee_id,
        pay_year=pay_year,
        pay_month=pay_month,
        payment_status=payment_status,
    )
    return PaginatedResponse(
        items=[SalaryRecordResponse.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )


@router.get("/records/{record_id}", response_model=SalaryRecordResponse)
async def get_salary_record(
    record_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(require_any_permission("payroll:read", "payroll:read_self")),
    db: AsyncSession = Depends(get_db),
) -> SalaryRecordResponse:
    """Get a specific monthly salary record."""
    record = await PayrollService(db).get_salary_record(record_id)
    if not ctx.has_permission("payroll:read") and record.employee_id != ctx.employee_id:
        raise ForbiddenError("You are not authorized to view another employee's salary record")
    return SalaryRecordResponse.model_validate(record)


@router.patch("/records/{record_id}/status", response_model=SalaryRecordResponse)
async def update_salary_record_status(
    record_id: uuid.UUID,
    payload: SalaryRecordStatusUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("payroll:write")),
    db: AsyncSession = Depends(get_db),
) -> SalaryRecordResponse:
    """Update payroll payment status (draft -> processed -> paid)."""
    meta = get_request_meta(request)
    record = await PayrollService(db).update_payment_status(
        record_id=record_id,
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return SalaryRecordResponse.model_validate(record)
