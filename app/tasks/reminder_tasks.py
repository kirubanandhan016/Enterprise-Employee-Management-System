"""Scheduled reminder Celery tasks."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import and_, select

from app.core.logging import get_logger
from app.db.session import SyncSessionLocal
from app.models.attendance import Attendance
from app.models.employee import Employee
from app.models.leave import LeaveRequest
from app.models.notification import Notification
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(
    bind=True,
    name="app.tasks.reminder_tasks.send_pending_leave_reminders_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=2,
)
def send_pending_leave_reminders_task(self) -> dict[str, int]:
    """Notify managers about pending leave requests older than 24 hours."""
    cutoff = datetime.now(UTC) - timedelta(hours=24)
    reminders_created = 0

    with SyncSessionLocal() as session:
        pending_requests = list(
            session.scalars(
                select(LeaveRequest).where(
                    and_(LeaveRequest.status == "pending", LeaveRequest.created_at <= cutoff)
                )
            ).all()
        )
        for req in pending_requests:
            emp = session.get(Employee, req.employee_id)
            if emp and emp.manager_id:
                manager = session.get(Employee, emp.manager_id)
                if manager:
                    session.add(
                        Notification(
                            user_id=manager.user_id,
                            title="Pending Leave Approval Reminder",
                            message=(
                                f"Leave request from {emp.full_name} "
                                f"({req.start_date} to {req.end_date}) is awaiting your review."
                            ),
                            notification_type="reminder",
                            channel="in_app",
                            metadata_json={"leave_request_id": str(req.id)},
                        )
                    )
                    reminders_created += 1
        session.commit()

    logger.info("pending_leave_reminders_sent", count=reminders_created)
    return {"reminders_created": reminders_created}


@celery_app.task(
    bind=True,
    name="app.tasks.reminder_tasks.send_attendance_checkin_reminders_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=2,
)
def send_attendance_checkin_reminders_task(self) -> dict[str, int]:
    """Remind active employees who have not checked in by mid-morning."""
    today = date.today()
    reminders_created = 0

    with SyncSessionLocal() as session:
        checked_in_ids = set(
            session.scalars(
                select(Attendance.employee_id).where(Attendance.work_date == today)
            ).all()
        )
        active_employees = list(
            session.scalars(select(Employee).where(Employee.status == "active")).all()
        )
        for emp in active_employees:
            if emp.id not in checked_in_ids:
                session.add(
                    Notification(
                        user_id=emp.user_id,
                        title="Daily Attendance Check-In Reminder",
                        message=f"Please remember to check in for {today}.",
                        notification_type="reminder",
                        channel="in_app",
                    )
                )
                reminders_created += 1
        session.commit()

    logger.info("attendance_checkin_reminders_sent", count=reminders_created)
    return {"reminders_created": reminders_created}
