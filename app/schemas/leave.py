"""Leave management schemas."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMBaseSchema

LeaveType = Literal["annual", "sick", "casual", "unpaid", "parental"]
LeaveStatus = Literal["pending", "approved", "rejected", "cancelled"]


class LeaveBalanceUpsert(BaseModel):
    """Allocate or update an employee's annual leave balance."""

    employee_id: uuid.UUID
    leave_type: LeaveType
    year: int = Field(ge=2020, le=2100)
    total_days: Decimal = Field(ge=0, le=365)


class LeaveBalanceResponse(ORMBaseSchema):
    """Leave balance representation including computed available days."""

    id: uuid.UUID
    employee_id: uuid.UUID
    leave_type: str
    year: int
    total_days: Decimal
    used_days: Decimal
    pending_days: Decimal
    available_days: Decimal


class LeaveRequestCreate(BaseModel):
    """Apply for leave."""

    employee_id: uuid.UUID | None = None
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=1000)

    @model_validator(mode="after")
    def validate_dates(self) -> "LeaveRequestCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class LeaveDecisionRequest(BaseModel):
    """Approve or reject a leave request."""

    comments: str | None = Field(default=None, max_length=1000)


class LeaveRequestResponse(ORMBaseSchema):
    """Leave request representation."""

    id: uuid.UUID
    employee_id: uuid.UUID
    leave_type: str
    start_date: date
    end_date: date
    total_days: Decimal
    reason: str
    status: str
    reviewer_id: uuid.UUID | None
    reviewed_at: datetime | None
    review_comments: str | None
    created_at: datetime
    updated_at: datetime
