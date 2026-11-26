"""Notification schemas."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseSchema

NotificationType = Literal["leave_update", "payroll", "performance", "reminder", "system"]
NotificationChannel = Literal["in_app", "email", "both"]


class NotificationCreate(BaseModel):
    """Create and optionally dispatch an email notification."""

    user_id: uuid.UUID
    title: str = Field(min_length=2, max_length=200)
    message: str = Field(min_length=2, max_length=4000)
    notification_type: NotificationType = "system"
    channel: NotificationChannel = "both"
    metadata_json: dict[str, Any] | None = None


class NotificationResponse(ORMBaseSchema):
    """Notification representation."""

    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    message: str
    notification_type: str
    channel: str
    is_read: bool
    read_at: datetime | None
    email_sent: bool
    email_sent_at: datetime | None
    metadata_json: dict[str, Any] | None
    created_at: datetime
