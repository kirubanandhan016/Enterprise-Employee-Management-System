"""Attendance schemas."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseSchema

AttendanceStatus = Literal["present", "half_day", "late", "remote", "absent"]


class CheckInRequest(BaseModel):
    """Employee check-in request."""

    employee_id: uuid.UUID | None = None
    work_date: date | None = None
    status: AttendanceStatus = "present"
    notes: str | None = Field(default=None, max_length=500)


class CheckOutRequest(BaseModel):
    """Employee check-out request."""

    employee_id: uuid.UUID | None = None
    work_date: date | None = None
    notes: str | None = Field(default=None, max_length=500)


class AttendanceResponse(ORMBaseSchema):
    """Attendance record response."""

    id: uuid.UUID
    employee_id: uuid.UUID
    work_date: date
    check_in_time: datetime
    check_out_time: datetime | None
    working_hours: Decimal | None
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime
