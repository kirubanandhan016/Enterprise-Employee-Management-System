"""Attendance tracking service."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.models.attendance import Attendance
from app.repositories.employee_repo import EmployeeRepository
from app.repositories.operations_repo import AttendanceRepository
from app.services.audit_service import AuditService
from app.utils.datetime_utils import calculate_working_hours


class AttendanceService:
    """Manages employee check-in, check-out, and attendance history."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.attendance = AttendanceRepository(session)
        self.employees = EmployeeRepository(session)
        self.audit = AuditService(session)

    async def check_in(
        self,
        *,
        employee_id: uuid.UUID,
        work_date: date | None = None,
        status: str = "present",
        notes: str | None = None,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Attendance:
        employee = await self.employees.get_by_id(employee_id)
        if employee is None or employee.status in {"terminated", "inactive"}:
            raise NotFoundError("Active employee not found")

        now = datetime.now(UTC)
        target_date = work_date or now.date()
        existing = await self.attendance.get_by_employee_and_date(employee_id, target_date)
        if existing is not None:
            raise ConflictError(f"Employee already checked in for {target_date}")

        record = Attendance(
            employee_id=employee_id,
            work_date=target_date,
            check_in_time=now,
            status=status,
            notes=notes,
        )
        await self.attendance.create(record)
        await self.audit.log_action(
            user_id=actor_id,
            action="attendance.check_in",
            resource_type="attendance",
            resource_id=str(record.id),
            details={"employee_id": str(employee_id), "work_date": str(target_date)},
            request_id=request_id,
        )
        await self.session.commit()
        return record

    async def check_out(
        self,
        *,
        employee_id: uuid.UUID,
        work_date: date | None = None,
        notes: str | None = None,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Attendance:
        now = datetime.now(UTC)
        target_date = work_date or now.date()
        record = await self.attendance.get_by_employee_and_date(employee_id, target_date)
        if record is None:
            raise NotFoundError(f"No check-in record found for {target_date}")
        if record.check_out_time is not None:
            raise ConflictError(f"Employee already checked out for {target_date}")

        check_in_utc = (
            record.check_in_time
            if record.check_in_time.tzinfo is not None
            else record.check_in_time.replace(tzinfo=UTC)
        )
        if now < check_in_utc:
            raise BusinessValidationError("Check-out time cannot precede check-in time")

        record.check_out_time = now
        record.working_hours = calculate_working_hours(check_in_utc, now)
        if notes:
            record.notes = f"{record.notes}\n{notes}".strip() if record.notes else notes

        await self.audit.log_action(
            user_id=actor_id,
            action="attendance.check_out",
            resource_type="attendance",
            resource_id=str(record.id),
            details={
                "employee_id": str(employee_id),
                "work_date": str(target_date),
                "working_hours": str(record.working_hours),
            },
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(record)
        return record

    async def list_attendance(
        self,
        *,
        offset: int,
        limit: int,
        employee_id: uuid.UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        status: str | None = None,
    ) -> tuple[list[Attendance], int]:
        return await self.attendance.list_attendance(
            offset=offset,
            limit=limit,
            employee_id=employee_id,
            start_date=start_date,
            end_date=end_date,
            status=status,
        )
