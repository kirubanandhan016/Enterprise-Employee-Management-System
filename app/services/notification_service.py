"""Notification management service."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.logging import get_logger
from app.models.notification import Notification
from app.repositories.operations_repo import NotificationRepository
from app.repositories.user_repo import UserRepository
from app.schemas.notification import NotificationCreate

logger = get_logger(__name__)


class NotificationService:
    """Creates, lists, and marks notifications as read with optional async email delivery."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.notifications = NotificationRepository(session)
        self.users = UserRepository(session)

    async def create_notification(self, data: NotificationCreate) -> Notification:
        user = await self.users.get_by_id(data.user_id)
        if user is None:
            raise NotFoundError("Target user not found")

        notif = Notification(**data.model_dump())
        await self.notifications.create(notif)
        await self.session.commit()

        if data.channel in {"email", "both"}:
            try:
                from app.tasks.email_tasks import send_notification_email_task

                send_notification_email_task.delay(
                    notification_id=str(notif.id),
                    to_email=user.email,
                    subject=notif.title,
                    body=notif.message,
                )
            except Exception as exc:
                logger.warning(
                    "celery_dispatch_skipped",
                    task="send_notification_email_task",
                    error=str(exc),
                )
        return notif

    async def list_user_notifications(
        self,
        *,
        user_id: uuid.UUID,
        offset: int,
        limit: int,
        unread_only: bool = False,
    ) -> tuple[list[Notification], int]:
        return await self.notifications.list_for_user(
            user_id=user_id,
            offset=offset,
            limit=limit,
            unread_only=unread_only,
        )

    async def mark_as_read(self, *, notification_id: uuid.UUID, user_id: uuid.UUID) -> Notification:
        notif = await self.notifications.get_by_id(notification_id)
        if notif is None:
            raise NotFoundError("Notification not found")
        if notif.user_id != user_id:
            raise ForbiddenError("Cannot access another user's notification")

        if not notif.is_read:
            notif.is_read = True
            notif.read_at = datetime.now(UTC)
            await self.session.commit()
            await self.session.refresh(notif)
        return notif
