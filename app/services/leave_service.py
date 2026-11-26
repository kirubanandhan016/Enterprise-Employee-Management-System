"""Leave management service: balances, applications, approval workflow, notifications."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.core.logging import get_logger
from app.models.leave import LeaveBalance, LeaveRequest
from app.models.notification import Notification
from app.repositories.employee_repo import EmployeeRepository
from app.repositories.operations_repo import LeaveBalanceRepository, LeaveRequestRepository
from app.schemas.leave import LeaveBalanceUpsert, LeaveRequestCreate
from app.services.audit_service import AuditService
from app.utils.datetime_utils import count_business_days

logger = get_logger(__name__)


class LeaveService:
    """Handles leave balances, applications, approvals, rejections, and cancellations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.balances = LeaveBalanceRepository(session)
        self.requests = LeaveRequestRepository(session)
        self.employees = EmployeeRepository(session)
        self.audit = AuditService(session)

    async def upsert_balance(
        self,
        *,
        data: LeaveBalanceUpsert,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> LeaveBalance:
        employee = await self.employees.get_by_id(data.employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")

        balance = await self.balances.get_balance(data.employee_id, data.leave_type, data.year)
        if balance is None:
            balance = LeaveBalance(
                employee_id=data.employee_id,
                leave_type=data.leave_type,
                year=data.year,
                total_days=data.total_days,
            )
            await self.balances.create(balance)
        else:
            if data.total_days < balance.used_days + balance.pending_days:
                raise BusinessValidationError(
                    "total_days cannot be less than already used and pending days"
                )
            balance.total_days = data.total_days

        await self.audit.log_action(
            user_id=actor_id,
            action="leave.balance_updated",
            resource_type="leave_balance",
            resource_id=str(balance.id),
            details={
                "employee_id": str(data.employee_id),
                "leave_type": data.leave_type,
                "year": data.year,
                "total_days": str(data.total_days),
            },
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(balance)
        return balance

    async def get_employee_balances(
        self, employee_id: uuid.UUID, year: int | None = None
    ) -> list[LeaveBalance]:
        if await self.employees.get_by_id(employee_id) is None:
            raise NotFoundError("Employee not found")
        return await self.balances.list_for_employee(employee_id, year)

    async def apply_leave(
        self,
        *,
        employee_id: uuid.UUID,
        data: LeaveRequestCreate,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> LeaveRequest:
        employee = await self.employees.get_by_id(employee_id)
        if employee is None or employee.status in {"terminated", "inactive"}:
            raise NotFoundError("Active employee not found")

        if await self.requests.has_overlapping_request(employee_id, data.start_date, data.end_date):
            raise ConflictError("An overlapping pending or approved leave request already exists")

        total_days = count_business_days(data.start_date, data.end_date)
        leave_year = data.start_date.year

        if data.leave_type != "unpaid":
            balance = await self.balances.get_balance(employee_id, data.leave_type, leave_year)
            if balance is None:
                raise BusinessValidationError(
                    f"No {data.leave_type} leave balance allocated for {leave_year}"
                )
            if balance.available_days < total_days:
                raise BusinessValidationError(
                    f"Insufficient {data.leave_type} leave balance: "
                    f"available {balance.available_days}, requested {total_days}"
                )
            balance.pending_days += total_days

        leave_req = LeaveRequest(
            employee_id=employee_id,
            leave_type=data.leave_type,
            start_date=data.start_date,
            end_date=data.end_date,
            total_days=total_days,
            reason=data.reason.strip(),
            status="pending",
        )
        await self.requests.create(leave_req)
        await self.audit.log_action(
            user_id=actor_id,
            action="leave.applied",
            resource_type="leave_request",
            resource_id=str(leave_req.id),
            details={
                "employee_id": str(employee_id),
                "leave_type": data.leave_type,
                "total_days": str(total_days),
            },
            request_id=request_id,
        )
        await self.session.commit()
        return leave_req

    async def review_leave(
        self,
        *,
        request_id_pk: uuid.UUID,
        decision: str,
        comments: str | None,
        reviewer_employee_id: uuid.UUID | None,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> LeaveRequest:
        leave_req = await self.requests.get_by_id(request_id_pk)
        if leave_req is None:
            raise NotFoundError("Leave request not found")
        if leave_req.status != "pending":
            raise BusinessValidationError(f"Leave request is already {leave_req.status}")
        if reviewer_employee_id and leave_req.employee_id == reviewer_employee_id:
            raise BusinessValidationError(
                "Employees cannot approve or reject their own leave request"
            )

        employee = await self.employees.get_by_id(leave_req.employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")

        if leave_req.leave_type != "unpaid":
            balance = await self.balances.get_balance(
                leave_req.employee_id,
                leave_req.leave_type,
                leave_req.start_date.year,
            )
            if balance is not None:
                balance.pending_days = max(
                    Decimal("0.00"), balance.pending_days - leave_req.total_days
                )
                if decision == "approved":
                    balance.used_days += leave_req.total_days

        leave_req.status = decision
        leave_req.reviewer_id = reviewer_employee_id
        leave_req.reviewed_at = datetime.now(UTC)
        leave_req.review_comments = comments

        notif = Notification(
            user_id=employee.user_id,
            title=f"Leave Request {decision.capitalize()}",
            message=(
                f"Your {leave_req.leave_type} leave request from {leave_req.start_date} "
                f"to {leave_req.end_date} ({leave_req.total_days} days) has been {decision}."
            ),
            notification_type="leave_update",
            channel="both",
            metadata_json={"leave_request_id": str(leave_req.id), "status": decision},
        )
        self.session.add(notif)

        await self.audit.log_action(
            user_id=actor_id,
            action=f"leave.{decision}",
            resource_type="leave_request",
            resource_id=str(leave_req.id),
            details={"employee_id": str(leave_req.employee_id), "comments": comments},
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(leave_req)

        try:
            from app.tasks.leave_tasks import send_leave_status_notification

            send_leave_status_notification.delay(
                notification_id=str(notif.id),
                recipient_email=employee.email,
                employee_name=employee.full_name,
                leave_type=leave_req.leave_type,
                status=decision,
                start_date=str(leave_req.start_date),
                end_date=str(leave_req.end_date),
            )
        except Exception as exc:
            logger.warning(
                "celery_dispatch_skipped",
                task="send_leave_status_notification",
                error=str(exc),
            )

        return leave_req

    async def cancel_leave(
        self,
        *,
        leave_request_id: uuid.UUID,
        actor_employee_id: uuid.UUID | None,
        actor_id: uuid.UUID,
        can_manage_any: bool = False,
        request_id: str | None = None,
    ) -> LeaveRequest:
        leave_req = await self.requests.get_by_id(leave_request_id)
        if leave_req is None:
            raise NotFoundError("Leave request not found")
        if not can_manage_any and leave_req.employee_id != actor_employee_id:
            raise BusinessValidationError("You can only cancel your own leave requests")
        if leave_req.status != "pending":
            raise BusinessValidationError("Only pending leave requests can be cancelled")

        if leave_req.leave_type != "unpaid":
            balance = await self.balances.get_balance(
                leave_req.employee_id,
                leave_req.leave_type,
                leave_req.start_date.year,
            )
            if balance is not None:
                balance.pending_days = max(
                    Decimal("0.00"), balance.pending_days - leave_req.total_days
                )

        leave_req.status = "cancelled"
        await self.audit.log_action(
            user_id=actor_id,
            action="leave.cancelled",
            resource_type="leave_request",
            resource_id=str(leave_req.id),
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(leave_req)
        return leave_req

    async def get_leave_request(self, leave_request_id: uuid.UUID) -> LeaveRequest:
        leave_req = await self.requests.get_by_id(leave_request_id)
        if leave_req is None:
            raise NotFoundError("Leave request not found")
        return leave_req

    async def list_requests(
        self,
        *,
        offset: int,
        limit: int,
        employee_id: uuid.UUID | None = None,
        status: str | None = None,
        leave_type: str | None = None,
        year: int | None = None,
    ) -> tuple[list[LeaveRequest], int]:
        return await self.requests.list_requests(
            offset=offset,
            limit=limit,
            employee_id=employee_id,
            status=status,
            leave_type=leave_type,
            year=year,
        )
