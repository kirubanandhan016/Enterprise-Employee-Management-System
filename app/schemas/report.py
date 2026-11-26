"""Reporting and audit log response schemas."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.schemas.common import ORMBaseSchema


class DepartmentBreakdownItem(BaseModel):
    """Employee count grouped by department."""

    department_id: uuid.UUID | None
    department_name: str
    employee_count: int


class EmployeeReportResponse(BaseModel):
    """Organization-wide employee summary report."""

    total_employees: int
    active_employees: int
    on_leave_employees: int
    inactive_or_terminated: int
    by_employment_type: dict[str, int]
    by_department: list[DepartmentBreakdownItem]


class AttendanceReportSummary(BaseModel):
    """Aggregated attendance report over a date range."""

    start_date: date
    end_date: date
    total_records: int
    total_working_hours: Decimal
    average_working_hours: Decimal
    by_status: dict[str, int]


class LeaveReportSummary(BaseModel):
    """Aggregated leave report for a year or period."""

    year: int
    total_requests: int
    total_requested_days: Decimal
    by_status: dict[str, int]
    by_leave_type: dict[str, int]


class PayrollReportSummary(BaseModel):
    """Monthly or annual payroll summary."""

    pay_year: int
    pay_month: int | None
    total_records: int
    total_basic_salary: Decimal
    total_allowances: Decimal
    total_deductions: Decimal
    total_bonus: Decimal
    total_net_salary: Decimal
    by_payment_status: dict[str, int]


class AuditLogResponse(ORMBaseSchema):
    """Audit log entry response."""

    id: uuid.UUID
    user_id: uuid.UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    ip_address: str | None
    user_agent: str | None
    request_id: str | None
    details: dict[str, Any] | None
    created_at: datetime
