"""Organizational reporting and audit log query service."""

import uuid
from collections import Counter
from datetime import date
from decimal import Decimal

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance import Attendance
from app.models.audit import AuditLog
from app.models.leave import LeaveRequest
from app.models.payroll import SalaryRecord
from app.repositories.employee_repo import EmployeeRepository
from app.repositories.operations_repo import AuditLogRepository
from app.schemas.report import (
    AttendanceReportSummary,
    DepartmentBreakdownItem,
    EmployeeReportResponse,
    LeaveReportSummary,
    PayrollReportSummary,
)


class ReportService:
    """Aggregates employee, attendance, leave, payroll reports and audit logs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.employees = EmployeeRepository(session)
        self.audit_logs = AuditLogRepository(session)

    async def employee_report(self) -> EmployeeReportResponse:
        counts = await self.employees.get_report_counts()
        by_status = counts["by_status"]
        total = sum(by_status.values())
        return EmployeeReportResponse(
            total_employees=total,
            active_employees=by_status.get("active", 0),
            on_leave_employees=by_status.get("on_leave", 0),
            inactive_or_terminated=by_status.get("inactive", 0) + by_status.get("terminated", 0),
            by_employment_type=counts["by_type"],
            by_department=[DepartmentBreakdownItem(**d) for d in counts["by_department"]],
        )

    async def attendance_report(
        self, *, start_date: date, end_date: date
    ) -> AttendanceReportSummary:
        stmt = select(Attendance).where(
            and_(Attendance.work_date >= start_date, Attendance.work_date <= end_date)
        )
        rows = list((await self.session.scalars(stmt)).all())
        total_hours = sum(
            (row.working_hours for row in rows if row.working_hours is not None),
            Decimal("0.00"),
        )
        completed_count = sum(1 for row in rows if row.working_hours is not None)
        avg_hours = (
            (total_hours / completed_count).quantize(Decimal("0.01"))
            if completed_count > 0
            else Decimal("0.00")
        )
        status_counts = dict(Counter(row.status for row in rows))
        return AttendanceReportSummary(
            start_date=start_date,
            end_date=end_date,
            total_records=len(rows),
            total_working_hours=total_hours,
            average_working_hours=avg_hours,
            by_status=status_counts,
        )

    async def leave_report(self, *, year: int) -> LeaveReportSummary:
        stmt = select(LeaveRequest).where(
            and_(
                LeaveRequest.start_date >= date(year, 1, 1),
                LeaveRequest.start_date <= date(year, 12, 31),
            )
        )
        rows = list((await self.session.scalars(stmt)).all())
        total_days = sum((row.total_days for row in rows), Decimal("0.00"))
        return LeaveReportSummary(
            year=year,
            total_requests=len(rows),
            total_requested_days=total_days,
            by_status=dict(Counter(row.status for row in rows)),
            by_leave_type=dict(Counter(row.leave_type for row in rows)),
        )

    async def payroll_report(
        self, *, pay_year: int, pay_month: int | None = None
    ) -> PayrollReportSummary:
        stmt = select(SalaryRecord).where(SalaryRecord.pay_year == pay_year)
        if pay_month is not None:
            stmt = stmt.where(SalaryRecord.pay_month == pay_month)
        rows = list((await self.session.scalars(stmt)).all())
        return PayrollReportSummary(
            pay_year=pay_year,
            pay_month=pay_month,
            total_records=len(rows),
            total_basic_salary=sum((r.basic_salary for r in rows), Decimal("0.00")),
            total_allowances=sum((r.allowances for r in rows), Decimal("0.00")),
            total_deductions=sum((r.deductions for r in rows), Decimal("0.00")),
            total_bonus=sum((r.bonus for r in rows), Decimal("0.00")),
            total_net_salary=sum((r.net_salary for r in rows), Decimal("0.00")),
            by_payment_status=dict(Counter(r.payment_status for r in rows)),
        )

    async def list_audit_logs(
        self,
        *,
        offset: int,
        limit: int,
        user_id: uuid.UUID | None = None,
        action: str | None = None,
        resource_type: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        return await self.audit_logs.list_logs(
            offset=offset,
            limit=limit,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
        )
