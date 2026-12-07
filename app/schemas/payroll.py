"""Payroll schemas."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMBaseSchema

PaymentStatus = Literal["draft", "processed", "paid"]


class SalaryStructureUpsert(BaseModel):
    """Create or update an employee's salary structure."""

    employee_id: uuid.UUID
    currency: str = Field(default="USD", min_length=3, max_length=8)
    basic_salary: Decimal = Field(gt=0)
    housing_allowance: Decimal = Field(default=Decimal("0.00"), ge=0)
    transport_allowance: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_allowances: Decimal = Field(default=Decimal("0.00"), ge=0)
    tax_deduction: Decimal = Field(default=Decimal("0.00"), ge=0)
    insurance_deduction: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_deductions: Decimal = Field(default=Decimal("0.00"), ge=0)
    effective_from: date
    is_active: bool = True

    @model_validator(mode="after")
    def validate_nonnegative_net_salary(self) -> "SalaryStructureUpsert":
        total_allowances = (
            self.housing_allowance
            + self.transport_allowance
            + self.other_allowances
        )
        total_deductions = (
            self.tax_deduction
            + self.insurance_deduction
            + self.other_deductions
        )
        if self.basic_salary + total_allowances - total_deductions < 0:
            raise ValueError("Total deductions cannot exceed basic salary plus allowances")
        return self


class SalaryStructureResponse(ORMBaseSchema):
    """Salary structure representation."""

    id: uuid.UUID
    employee_id: uuid.UUID
    currency: str
    basic_salary: Decimal
    housing_allowance: Decimal
    transport_allowance: Decimal
    other_allowances: Decimal
    tax_deduction: Decimal
    insurance_deduction: Decimal
    other_deductions: Decimal
    total_allowances: Decimal
    total_deductions: Decimal
    net_salary: Decimal
    effective_from: date
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SalaryRecordCreate(BaseModel):
    """Create a monthly payroll record for an employee."""

    employee_id: uuid.UUID
    pay_year: int = Field(ge=2020, le=2100)
    pay_month: int = Field(ge=1, le=12)
    bonus: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: str | None = Field(default=None, max_length=1000)


class PayrollBatchGenerateRequest(BaseModel):
    """Generate monthly payroll records for all active employees with salary structures."""

    pay_year: int = Field(ge=2020, le=2100)
    pay_month: int = Field(ge=1, le=12)
    department_id: uuid.UUID | None = None
    run_async: bool = False


class SalaryRecordStatusUpdate(BaseModel):
    """Update payment status of a payroll record."""

    payment_status: PaymentStatus
    notes: str | None = Field(default=None, max_length=1000)


class SalaryRecordResponse(ORMBaseSchema):
    """Monthly payroll record response."""

    id: uuid.UUID
    employee_id: uuid.UUID
    pay_year: int
    pay_month: int
    basic_salary: Decimal
    allowances: Decimal
    deductions: Decimal
    bonus: Decimal
    net_salary: Decimal
    currency: str
    payment_status: str
    paid_at: datetime | None
    notes: str | None
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
