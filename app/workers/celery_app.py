"""Celery application configuration, beat schedule, and failure logging."""

from celery import Celery
from celery.schedules import crontab
from celery.signals import task_failure

from app.core.config import settings
from app.core.logging import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)

celery_app = Celery(
    "eems_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.email_tasks",
        "app.tasks.leave_tasks",
        "app.tasks.payroll_tasks",
        "app.tasks.reminder_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_default_retry_delay=30,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "daily-pending-leave-reminders": {
            "task": "app.tasks.reminder_tasks.send_pending_leave_reminders_task",
            "schedule": crontab(hour=9, minute=0),
        },
        "daily-attendance-checkin-reminders": {
            "task": "app.tasks.reminder_tasks.send_attendance_checkin_reminders_task",
            "schedule": crontab(hour=10, minute=30, day_of_week="mon-fri"),
        },
    },
)


@task_failure.connect
def handle_task_failure(
    sender=None, task_id=None, exception=None, args=None, kwargs=None, **_extra
) -> None:
    """Log Celery task failures with structured context."""
    logger.error(
        "celery_task_failed",
        task_name=getattr(sender, "name", str(sender)),
        task_id=task_id,
        error=str(exception),
        args=args,
        kwargs=kwargs,
    )
