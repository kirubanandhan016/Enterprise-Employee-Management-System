"""Email delivery Celery tasks with retry handling."""

import smtplib
import uuid
from datetime import UTC, datetime
from email.message import EmailMessage

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import SyncSessionLocal
from app.models.notification import Notification
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


def deliver_email(*, to_email: str, subject: str, body: str) -> None:
    """Send an email via SMTP when enabled, or log dispatch cleanly."""
    if not settings.SMTP_ENABLED:
        logger.info("email_dispatched_mock", to_email=to_email, subject=subject)
        return

    msg = EmailMessage()
    msg["From"] = settings.EMAIL_FROM
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
        server.starttls()
        if settings.SMTP_USER and settings.SMTP_PASSWORD:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)
    logger.info("email_dispatched_smtp", to_email=to_email, subject=subject)


@celery_app.task(
    bind=True,
    name="app.tasks.email_tasks.send_email_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_email_task(self, *, to_email: str, subject: str, body: str) -> dict[str, str]:
    """Send a generic transactional email asynchronously."""
    deliver_email(to_email=to_email, subject=subject, body=body)
    return {"status": "sent", "to_email": to_email}


@celery_app.task(
    bind=True,
    name="app.tasks.email_tasks.send_notification_email_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_notification_email_task(
    self,
    *,
    notification_id: str,
    to_email: str,
    subject: str,
    body: str,
) -> dict[str, str]:
    """Send a notification email and mark the DB notification record as sent."""
    deliver_email(to_email=to_email, subject=subject, body=body)
    with SyncSessionLocal() as session:
        notif = session.get(Notification, uuid.UUID(notification_id))
        if notif is not None:
            notif.email_sent = True
            notif.email_sent_at = datetime.now(UTC)
            session.commit()
    return {"status": "sent", "notification_id": notification_id}
