"""Department schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseSchema


class DepartmentCreate(BaseModel):
    """Create a new department."""

    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    description: str | None = None
    manager_id: uuid.UUID | None = None


class DepartmentUpdate(BaseModel):
    """Partial department update."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    code: str | None = Field(default=None, min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    description: str | None = None
    manager_id: uuid.UUID | None = None
    is_active: bool | None = None


class DepartmentAssignManager(BaseModel):
    """Assign a manager to a department."""

    manager_id: uuid.UUID


class DepartmentAssignEmployee(BaseModel):
    """Assign an employee to a department."""

    employee_id: uuid.UUID


class DepartmentResponse(ORMBaseSchema):
    """Department representation."""

    id: uuid.UUID
    name: str
    code: str
    description: str | None
    manager_id: uuid.UUID | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
