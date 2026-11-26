"""Performance review and goals management endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUserContext,
    get_pagination,
    get_request_meta,
    require_any_permission,
    require_permissions,
)
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.performance import (
    PerformanceAcknowledgeRequest,
    PerformanceReviewCreate,
    PerformanceReviewResponse,
    PerformanceReviewUpdate,
    ReviewStatus,
)
from app.services.performance_service import PerformanceService
from app.utils.pagination import PaginationParams, total_pages_for

router = APIRouter(prefix="/performance", tags=["Performance Management"])


@router.post(
    "/reviews", response_model=PerformanceReviewResponse, status_code=status.HTTP_201_CREATED
)
async def create_performance_review(
    payload: PerformanceReviewCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("performance:write")),
    db: AsyncSession = Depends(get_db),
) -> PerformanceReviewResponse:
    """Create a performance review with goals, rating, and manager feedback."""
    meta = get_request_meta(request)
    review = await PerformanceService(db).create_review(
        data=payload,
        reviewer_employee_id=ctx.employee_id,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return PerformanceReviewResponse.model_validate(review)


@router.get("/reviews", response_model=PaginatedResponse[PerformanceReviewResponse])
async def list_performance_reviews(
    employee_id: uuid.UUID | None = Query(default=None),
    reviewer_id: uuid.UUID | None = Query(default=None),
    review_status: ReviewStatus | None = Query(default=None, alias="status"),
    pagination: PaginationParams = Depends(get_pagination),
    ctx: CurrentUserContext = Depends(
        require_any_permission("performance:read", "performance:read_self")
    ),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[PerformanceReviewResponse]:
    """List performance reviews with filters and pagination."""
    if not ctx.has_permission("performance:read"):
        if ctx.employee_id is None:
            return PaginatedResponse(
                items=[],
                total=0,
                page=pagination.page,
                page_size=pagination.page_size,
                total_pages=0,
            )
        employee_id = ctx.employee_id

    items, total = await PerformanceService(db).list_reviews(
        offset=pagination.offset,
        limit=pagination.limit,
        employee_id=employee_id,
        reviewer_id=reviewer_id,
        status=review_status,
    )
    return PaginatedResponse(
        items=[PerformanceReviewResponse.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages_for(total, pagination.page_size),
    )


@router.get("/reviews/{review_id}", response_model=PerformanceReviewResponse)
async def get_performance_review(
    review_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(
        require_any_permission("performance:read", "performance:read_self")
    ),
    db: AsyncSession = Depends(get_db),
) -> PerformanceReviewResponse:
    """Fetch a performance review by ID."""
    review = await PerformanceService(db).get_review(review_id)
    if not ctx.has_permission("performance:read") and review.employee_id != ctx.employee_id:
        raise ForbiddenError("You can only view your own performance reviews")
    return PerformanceReviewResponse.model_validate(review)


@router.patch("/reviews/{review_id}", response_model=PerformanceReviewResponse)
async def update_performance_review(
    review_id: uuid.UUID,
    payload: PerformanceReviewUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("performance:write")),
    db: AsyncSession = Depends(get_db),
) -> PerformanceReviewResponse:
    """Update goals, rating, or manager feedback on an unacknowledged review."""
    meta = get_request_meta(request)
    review = await PerformanceService(db).update_review(
        review_id=review_id,
        data=payload,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return PerformanceReviewResponse.model_validate(review)


@router.post("/reviews/{review_id}/acknowledge", response_model=PerformanceReviewResponse)
async def acknowledge_performance_review(
    review_id: uuid.UUID,
    payload: PerformanceAcknowledgeRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("performance:acknowledge")),
    db: AsyncSession = Depends(get_db),
) -> PerformanceReviewResponse:
    """Employee acknowledges a submitted performance review and optionally adds comments."""
    meta = get_request_meta(request)
    review = await PerformanceService(db).acknowledge_review(
        review_id=review_id,
        employee_id=ctx.employee_id,
        employee_comments=payload.employee_comments,
        actor_id=ctx.user.id,
        request_id=meta.request_id,
    )
    return PerformanceReviewResponse.model_validate(review)
