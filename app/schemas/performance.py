"""Performance review schemas."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseSchema

GoalStatus = Literal["not_started", "in_progress", "completed", "exceeded"]
ReviewStatus = Literal["draft", "submitted", "acknowledged"]


class GoalItem(BaseModel):
    """Individual performance goal inside a review."""

    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    status: GoalStatus = "in_progress"
    target_date: date | None = None
    score: int | None = Field(default=None, ge=1, le=5)


class PerformanceReviewCreate(BaseModel):
    """Create a performance review."""

    employee_id: uuid.UUID
    review_period: str = Field(min_length=3, max_length=64)
    review_date: date
    rating: int = Field(ge=1, le=5)
    goals: list[GoalItem] = Field(default_factory=list)
    strengths: str | None = None
    areas_for_improvement: str | None = None
    manager_feedback: str | None = None
    status: Literal["draft", "submitted"] = "draft"


class PerformanceReviewUpdate(BaseModel):
    """Update an existing performance review."""

    rating: int | None = Field(default=None, ge=1, le=5)
    goals: list[GoalItem] | None = None
    strengths: str | None = None
    areas_for_improvement: str | None = None
    manager_feedback: str | None = None
    status: Literal["draft", "submitted"] | None = None


class PerformanceAcknowledgeRequest(BaseModel):
    """Employee acknowledgement and self-comments on a submitted review."""

    employee_comments: str | None = Field(default=None, max_length=2000)


class PerformanceReviewResponse(ORMBaseSchema):
    """Performance review response."""

    id: uuid.UUID
    employee_id: uuid.UUID
    reviewer_id: uuid.UUID | None
    review_period: str
    review_date: date
    rating: int
    goals: list[GoalItem]
    strengths: str | None
    areas_for_improvement: str | None
    manager_feedback: str | None
    employee_comments: str | None
    status: str
    created_at: datetime
    updated_at: datetime
