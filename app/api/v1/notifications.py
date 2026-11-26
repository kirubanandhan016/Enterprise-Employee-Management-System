"""Notification endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserContext, get_pagination, require_permissions
from app.db.session import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.notification import NotificationCreate, NotificationResponse
from app.services.notification_service import NotificationService
from app.utils.pagination import PaginationParams, total_pages_for

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=PaginatedResponse[NotificationResponse])
async def list_my_notifications(
    unread_only: bool = Query(default=False),
    pagination: PaginationParams = Depends(get_pagination),
    ctx: CurrentUserContext = Depends(require_permissions("notifications:read")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[NotificationResponse]:
    """List notifications for the authenticated user."""
    items, total = await NotificationService(db).list_user_notifications(
        user_id=ctx.user.id,
        offset=pagination.offset,
        limit=pagination.limit,
        unread_only=unread_only,
    )
    return PaginatedResponse(
        items=[NotificationResponse.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )


@router.post("", response_model=NotificationResponse, status_code=status.HTTP_201_CREATED)
async def send_notification(
    payload: NotificationCreate,
    _: CurrentUserContext = Depends(require_permissions("notifications:write")),
    db: AsyncSession = Depends(get_db),
) -> NotificationResponse:
    """Create a notification and optionally enqueue email delivery."""
    notif = await NotificationService(db).create_notification(payload)
    return NotificationResponse.model_validate(notif)


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
async def mark_notification_read(
    notification_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(require_permissions("notifications:read")),
    db: AsyncSession = Depends(get_db),
) -> NotificationResponse:
    """Mark a notification as read."""
    notif = await NotificationService(db).mark_as_read(
        notification_id=notification_id,
        user_id=ctx.user.id,
    )
    return NotificationResponse.model_validate(notif)
