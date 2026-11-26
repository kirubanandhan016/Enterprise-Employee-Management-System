"""Repositories for Attendance, Leave, Payroll, Performance, Notifications, and Audit Logs."""

import uuid
from datetime import date

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance import Attendance
from app.models.audit import AuditLog
from app.models.leave import LeaveBalance, LeaveRequest
from app.models.notification import Notification
from app.models.payroll import SalaryRecord, SalaryStructure
from app.models.performance import PerformanceReview
from app.repositories.base import BaseRepository


class AttendanceRepository(BaseRepository[Attendance]):
    """Data access for daily attendance records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Attendance)

    async def get_by_employee_and_date(
        self, employee_id: uuid.UUID, work_date: date
    ) -> Attendance | None:
        stmt = select(Attendance).where(
            and_(Attendance.employee_id == employee_id, Attendance.work_date == work_date)
        )
        return await self.session.scalar(stmt)

    async def list_attendance(
        self,
        offset: int,
        limit: int,
        employee_id: uuid.UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        status: str | None = None,
    ) -> tuple[list[Attendance], int]:
        stmt = select(Attendance)
        if employee_id is not None:
            stmt = stmt.where(Attendance.employee_id == employee_id)
        if start_date is not None:
            stmt = stmt.where(Attendance.work_date >= start_date)
        if end_date is not None:
            stmt = stmt.where(Attendance.work_date <= end_date)
        if status is not None:
            stmt = stmt.where(Attendance.status == status)
        stmt = stmt.order_by(Attendance.work_date.desc(), Attendance.check_in_time.desc())
        return await self.count_and_fetch(stmt, offset, limit)


class LeaveBalanceRepository(BaseRepository[LeaveBalance]):
    """Data access for employee leave balances."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, LeaveBalance)

    async def get_balance(
        self, employee_id: uuid.UUID, leave_type: str, year: int
    ) -> LeaveBalance | None:
        stmt = select(LeaveBalance).where(
            and_(
                LeaveBalance.employee_id == employee_id,
                LeaveBalance.leave_type == leave_type,
                LeaveBalance.year == year,
            )
        )
        return await self.session.scalar(stmt)

    async def list_for_employee(
        self, employee_id: uuid.UUID, year: int | None = None
    ) -> list[LeaveBalance]:
        stmt = select(LeaveBalance).where(LeaveBalance.employee_id == employee_id)
        if year is not None:
            stmt = stmt.where(LeaveBalance.year == year)
        stmt = stmt.order_by(LeaveBalance.year.desc(), LeaveBalance.leave_type.asc())
        return list((await self.session.scalars(stmt)).all())


class LeaveRequestRepository(BaseRepository[LeaveRequest]):
    """Data access for leave requests."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, LeaveRequest)

    async def has_overlapping_request(
        self, employee_id: uuid.UUID, start_date: date, end_date: date
    ) -> bool:
        stmt = select(LeaveRequest).where(
            and_(
                LeaveRequest.employee_id == employee_id,
                LeaveRequest.status.in_(["pending", "approved"]),
                LeaveRequest.start_date <= end_date,
                LeaveRequest.end_date >= start_date,
            )
        )
        return (await self.session.scalar(stmt)) is not None

    async def list_requests(
        self,
        offset: int,
        limit: int,
        employee_id: uuid.UUID | None = None,
        status: str | None = None,
        leave_type: str | None = None,
        year: int | None = None,
    ) -> tuple[list[LeaveRequest], int]:
        stmt = select(LeaveRequest)
        if employee_id is not None:
            stmt = stmt.where(LeaveRequest.employee_id == employee_id)
        if status is not None:
            stmt = stmt.where(LeaveRequest.status == status)
        if leave_type is not None:
            stmt = stmt.where(LeaveRequest.leave_type == leave_type)
        if year is not None:
            stmt = stmt.where(
                and_(
                    LeaveRequest.start_date >= date(year, 1, 1),
                    LeaveRequest.start_date <= date(year, 12, 31),
                )
            )
        stmt = stmt.order_by(LeaveRequest.created_at.desc())
        return await self.count_and_fetch(stmt, offset, limit)


class SalaryStructureRepository(BaseRepository[SalaryStructure]):
    """Data access for employee salary structures."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SalaryStructure)

    async def get_by_employee_id(self, employee_id: uuid.UUID) -> SalaryStructure | None:
        return await self.session.scalar(
            select(SalaryStructure).where(SalaryStructure.employee_id == employee_id)
        )


class SalaryRecordRepository(BaseRepository[SalaryRecord]):
    """Data access for monthly salary records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SalaryRecord)

    async def get_by_period(
        self, employee_id: uuid.UUID, pay_year: int, pay_month: int
    ) -> SalaryRecord | None:
        stmt = select(SalaryRecord).where(
            and_(
                SalaryRecord.employee_id == employee_id,
                SalaryRecord.pay_year == pay_year,
                SalaryRecord.pay_month == pay_month,
            )
        )
        return await self.session.scalar(stmt)

    async def list_records(
        self,
        offset: int,
        limit: int,
        employee_id: uuid.UUID | None = None,
        pay_year: int | None = None,
        pay_month: int | None = None,
        payment_status: str | None = None,
    ) -> tuple[list[SalaryRecord], int]:
        stmt = select(SalaryRecord)
        if employee_id is not None:
            stmt = stmt.where(SalaryRecord.employee_id == employee_id)
        if pay_year is not None:
            stmt = stmt.where(SalaryRecord.pay_year == pay_year)
        if pay_month is not None:
            stmt = stmt.where(SalaryRecord.pay_month == pay_month)
        if payment_status is not None:
            stmt = stmt.where(SalaryRecord.payment_status == payment_status)
        stmt = stmt.order_by(SalaryRecord.pay_year.desc(), SalaryRecord.pay_month.desc())
        return await self.count_and_fetch(stmt, offset, limit)


class PerformanceReviewRepository(BaseRepository[PerformanceReview]):
    """Data access for performance reviews."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, PerformanceReview)

    async def get_by_employee_and_period(
        self, employee_id: uuid.UUID, review_period: str
    ) -> PerformanceReview | None:
        stmt = select(PerformanceReview).where(
            and_(
                PerformanceReview.employee_id == employee_id,
                PerformanceReview.review_period == review_period,
            )
        )
        return await self.session.scalar(stmt)

    async def list_reviews(
        self,
        offset: int,
        limit: int,
        employee_id: uuid.UUID | None = None,
        reviewer_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> tuple[list[PerformanceReview], int]:
        stmt = select(PerformanceReview)
        if employee_id is not None:
            stmt = stmt.where(PerformanceReview.employee_id == employee_id)
        if reviewer_id is not None:
            stmt = stmt.where(PerformanceReview.reviewer_id == reviewer_id)
        if status is not None:
            stmt = stmt.where(PerformanceReview.status == status)
        stmt = stmt.order_by(PerformanceReview.review_date.desc())
        return await self.count_and_fetch(stmt, offset, limit)


class NotificationRepository(BaseRepository[Notification]):
    """Data access for user notifications."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Notification)

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        offset: int,
        limit: int,
        unread_only: bool = False,
    ) -> tuple[list[Notification], int]:
        stmt = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        stmt = stmt.order_by(Notification.created_at.desc())
        return await self.count_and_fetch(stmt, offset, limit)


class AuditLogRepository(BaseRepository[AuditLog]):
    """Data access for audit log queries."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, AuditLog)

    async def list_logs(
        self,
        offset: int,
        limit: int,
        user_id: uuid.UUID | None = None,
        action: str | None = None,
        resource_type: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        stmt = select(AuditLog)
        if user_id is not None:
            stmt = stmt.where(AuditLog.user_id == user_id)
        if action is not None:
            stmt = stmt.where(AuditLog.action == action)
        if resource_type is not None:
            stmt = stmt.where(AuditLog.resource_type == resource_type)
        stmt = stmt.order_by(AuditLog.created_at.desc())
        return await self.count_and_fetch(stmt, offset, limit)
