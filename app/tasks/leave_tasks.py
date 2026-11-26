"""Leave notification Celery tasks."""

import uuid
from datetime import UTC, datetime

from app.core.logging import get_logger
from app.db.session import SyncSessionLocal
from app.models.notification import Notification
from app.tasks.email_tasks import deliver_email
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(
    bind=True,
    name="app.tasks.leave_tasks.send_leave_status_notification",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def send_leave_status_notification(
    self,
    *,
    notification_id: str,
    recipient_email: str,
    employee_name: str,
    leave_type: str,
    status: str,
    start_date: str,
    end_date: str,
) -> dict[str, str]:
    """Dispatch email notification after a leave request is approved or rejected."""
    subject = f"Leave Request {status.capitalize()} ({start_date} to {end_date})"
    body = (
        f"Hello {employee_name},\n\n"
        f"Your {leave_type} leave request from {start_date} to {end_date} "
        f"has been {status}.\n\n"
        "Regards,\nEEMS HR Team"
    )
    deliver_email(to_email=recipient_email, subject=subject, body=body)

    with SyncSessionLocal() as session:
        notif = session.get(Notification, uuid.UUID(notification_id))
        if notif is not None:
            notif.email_sent = True
            notif.email_sent_at = datetime.now(UTC)
            session.commit()

    logger.info(
        "leave_notification_processed",
        notification_id=notification_id,
        status=status,
        recipient_email=recipient_email,
    )
    return {"status": "sent", "notification_id": notification_id}
