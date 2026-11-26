"""Employee and employee document schemas."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMBaseSchema

EmploymentType = Literal["full_time", "part_time", "contract", "intern"]
EmployeeStatus = Literal["active", "on_leave", "terminated", "inactive"]
DocumentType = Literal["contract", "id_proof", "tax_form", "certificate", "other"]


class EmployeeCreate(BaseModel):
    """Create an employee (and linked user account if user_id is not supplied)."""

    employee_code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    job_title: str = Field(min_length=2, max_length=120)
    employment_type: EmploymentType = "full_time"
    hire_date: date
    date_of_birth: date | None = None
    address: str | None = None
    emergency_contact: str | None = Field(default=None, max_length=255)
    department_id: uuid.UUID | None = None
    manager_id: uuid.UUID | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    role_name: str = "employee"


class EmployeeUpdate(BaseModel):
    """Update employee profile fields."""

    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=32)
    job_title: str | None = Field(default=None, min_length=2, max_length=120)
    employment_type: EmploymentType | None = None
    status: EmployeeStatus | None = None
    termination_date: date | None = None
    date_of_birth: date | None = None
    address: str | None = None
    emergency_contact: str | None = Field(default=None, max_length=255)
    department_id: uuid.UUID | None = None
    manager_id: uuid.UUID | None = None


class EmployeeResponse(ORMBaseSchema):
    """Employee profile response."""

    id: uuid.UUID
    user_id: uuid.UUID
    employee_code: str
    first_name: str
    last_name: str
    email: EmailStr
    phone: str | None
    job_title: str
    employment_type: str
    status: str
    hire_date: date
    termination_date: date | None
    date_of_birth: date | None
    address: str | None
    emergency_contact: str | None
    department_id: uuid.UUID | None
    manager_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class EmployeeDocumentResponse(ORMBaseSchema):
    """Employee uploaded document metadata."""

    id: uuid.UUID
    employee_id: uuid.UUID
    title: str
    document_type: str
    file_name: str
    content_type: str
    file_size: int
    uploaded_by: uuid.UUID | None
    created_at: datetime
