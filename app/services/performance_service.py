"""Performance management service: reviews, goals, ratings, feedback, acknowledgement."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.models.notification import Notification
from app.models.performance import PerformanceReview
from app.repositories.employee_repo import EmployeeRepository
from app.repositories.operations_repo import PerformanceReviewRepository
from app.schemas.performance import PerformanceReviewCreate, PerformanceReviewUpdate
from app.services.audit_service import AuditService


class PerformanceService:
    """Handles employee performance reviews, goals, ratings, and manager feedback."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.reviews = PerformanceReviewRepository(session)
        self.employees = EmployeeRepository(session)
        self.audit = AuditService(session)

    async def create_review(
        self,
        *,
        data: PerformanceReviewCreate,
        reviewer_employee_id: uuid.UUID | None,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> PerformanceReview:
        employee = await self.employees.get_by_id(data.employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")
        if reviewer_employee_id and reviewer_employee_id == data.employee_id:
            raise BusinessValidationError("An employee cannot create their own performance review")

        if await self.reviews.get_by_employee_and_period(data.employee_id, data.review_period):
            raise ConflictError(
                f"Performance review already exists for period '{data.review_period}'"
            )

        review = PerformanceReview(
            employee_id=data.employee_id,
            reviewer_id=reviewer_employee_id,
            review_period=data.review_period.strip(),
            review_date=data.review_date,
            rating=data.rating,
            goals=[goal.model_dump(mode="json") for goal in data.goals],
            strengths=data.strengths,
            areas_for_improvement=data.areas_for_improvement,
            manager_feedback=data.manager_feedback,
            status=data.status,
        )
        await self.reviews.create(review)

        if data.status == "submitted":
            self.session.add(
                Notification(
                    user_id=employee.user_id,
                    title=f"Performance Review Submitted ({review.review_period})",
                    message="A performance review has been submitted for your acknowledgement.",
                    notification_type="performance",
                    channel="in_app",
                )
            )

        await self.audit.log_action(
            user_id=actor_id,
            action="performance.review_created",
            resource_type="performance_review",
            resource_id=str(review.id),
            details={"employee_id": str(data.employee_id), "period": data.review_period},
            request_id=request_id,
        )
        await self.session.commit()
        return review

    async def get_review(self, review_id: uuid.UUID) -> PerformanceReview:
        review = await self.reviews.get_by_id(review_id)
        if review is None:
            raise NotFoundError("Performance review not found")
        return review

    async def list_reviews(
        self,
        *,
        offset: int,
        limit: int,
        employee_id: uuid.UUID | None = None,
        reviewer_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> tuple[list[PerformanceReview], int]:
        return await self.reviews.list_reviews(
            offset=offset,
            limit=limit,
            employee_id=employee_id,
            reviewer_id=reviewer_id,
            status=status,
        )

    async def update_review(
        self,
        *,
        review_id: uuid.UUID,
        data: PerformanceReviewUpdate,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> PerformanceReview:
        review = await self.get_review(review_id)
        if review.status == "acknowledged":
            raise BusinessValidationError("Acknowledged performance reviews cannot be modified")

        update_data = data.model_dump(exclude_unset=True)
        if "goals" in update_data and data.goals is not None:
            update_data["goals"] = [goal.model_dump(mode="json") for goal in data.goals]

        for field, value in update_data.items():
            setattr(review, field, value)

        await self.audit.log_action(
            user_id=actor_id,
            action="performance.review_updated",
            resource_type="performance_review",
            resource_id=str(review.id),
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(review)
        return review

    async def acknowledge_review(
        self,
        *,
        review_id: uuid.UUID,
        employee_id: uuid.UUID | None,
        employee_comments: str | None,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> PerformanceReview:
        review = await self.get_review(review_id)
        if employee_id is None or review.employee_id != employee_id:
            raise BusinessValidationError("Only the reviewed employee can acknowledge this review")
        if review.status != "submitted":
            raise BusinessValidationError("Only submitted reviews can be acknowledged")

        review.status = "acknowledged"
        if employee_comments is not None:
            review.employee_comments = employee_comments

        await self.audit.log_action(
            user_id=actor_id,
            action="performance.review_acknowledged",
            resource_type="performance_review",
            resource_id=str(review.id),
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(review)
        return review
