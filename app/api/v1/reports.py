"""Organizational reporting endpoints."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserContext, require_permissions
from app.db.session import get_db
from app.schemas.report import (
    AttendanceReportSummary,
    EmployeeReportResponse,
    LeaveReportSummary,
    PayrollReportSummary,
)
from app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/employees", response_model=EmployeeReportResponse)
async def get_employee_report(
    _: CurrentUserContext = Depends(require_permissions("reports:read")),
    db: AsyncSession = Depends(get_db),
) -> EmployeeReportResponse:
    """Return workforce headcount breakdown by status, employment type, and department."""
    return await ReportService(db).employee_report()


@router.get("/attendance", response_model=AttendanceReportSummary)
async def get_attendance_report(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    _: CurrentUserContext = Depends(require_permissions("reports:read")),
    db: AsyncSession = Depends(get_db),
) -> AttendanceReportSummary:
    """Return attendance metrics over a date range (defaults to last 30 days)."""
    effective_end = end_date or date.today()
    effective_start = start_date or (effective_end - timedelta(days=30))
    return await ReportService(db).attendance_report(
        start_date=effective_start,
        end_date=effective_end,
    )


@router.get("/leaves", response_model=LeaveReportSummary)
async def get_leave_report(
    year: int = Query(default_factory=lambda: date.today().year, ge=2020, le=2100),
    _: CurrentUserContext = Depends(require_permissions("reports:read")),
    db: AsyncSession = Depends(get_db),
) -> LeaveReportSummary:
    """Return leave utilization summary for a given year."""
    return await ReportService(db).leave_report(year=year)


@router.get("/payroll", response_model=PayrollReportSummary)
async def get_payroll_report(
    pay_year: int = Query(default_factory=lambda: date.today().year, ge=2020, le=2100),
    pay_month: int | None = Query(default=None, ge=1, le=12),
    _: CurrentUserContext = Depends(require_permissions("reports:read", "payroll:read")),
    db: AsyncSession = Depends(get_db),
) -> PayrollReportSummary:
    """Return aggregated payroll totals (requires both reports:read and payroll:read)."""
    return await ReportService(db).payroll_report(pay_year=pay_year, pay_month=pay_month)
