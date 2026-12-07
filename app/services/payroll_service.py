"""Payroll service: salary structures, monthly payroll records, and batch generation."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.core.logging import get_logger
from app.models.notification import Notification
from app.models.payroll import SalaryRecord, SalaryStructure
from app.repositories.employee_repo import EmployeeRepository
from app.repositories.operations_repo import SalaryRecordRepository, SalaryStructureRepository
from app.schemas.payroll import (
    SalaryRecordCreate,
    SalaryRecordStatusUpdate,
    SalaryStructureUpsert,
)
from app.services.audit_service import AuditService

logger = get_logger(__name__)


class PayrollService:
    """Manages employee salary structures and monthly payroll processing."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.structures = SalaryStructureRepository(session)
        self.records = SalaryRecordRepository(session)
        self.employees = EmployeeRepository(session)
        self.audit = AuditService(session)

    async def upsert_salary_structure(
        self,
        *,
        data: SalaryStructureUpsert,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> SalaryStructure:
        employee = await self.employees.get_by_id(data.employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")

        structure = await self.structures.get_by_employee_id(data.employee_id)
        if structure is None:
            structure = SalaryStructure(**data.model_dump())
            await self.structures.create(structure)
            action = "payroll.structure_created"
        else:
            for field, value in data.model_dump(exclude={"employee_id"}).items():
                setattr(structure, field, value)
            action = "payroll.structure_updated"

        await self.audit.log_action(
            user_id=actor_id,
            action=action,
            resource_type="salary_structure",
            resource_id=str(structure.id),
            details={"employee_id": str(data.employee_id)},
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(structure)
        return structure

    async def get_salary_structure(self, employee_id: uuid.UUID) -> SalaryStructure:
        structure = await self.structures.get_by_employee_id(employee_id)
        if structure is None:
            raise NotFoundError("Salary structure not found for employee")
        return structure

    async def create_salary_record(
        self,
        *,
        data: SalaryRecordCreate,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> SalaryRecord:
        employee = await self.employees.get_by_id(data.employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")

        if await self.records.get_by_period(data.employee_id, data.pay_year, data.pay_month):
            raise ConflictError(
                f"Salary record already exists for {data.pay_year}-{data.pay_month:02d}"
            )

        structure = await self.structures.get_by_employee_id(data.employee_id)
        if structure is None or not structure.is_active:
            raise BusinessValidationError("Employee does not have an active salary structure")

        allowances = structure.total_allowances
        deductions = structure.total_deductions
        net_salary = structure.basic_salary + allowances + data.bonus - deductions
        if net_salary < Decimal("0.00"):
            raise BusinessValidationError("Computed net salary cannot be negative")

        record = SalaryRecord(
            employee_id=data.employee_id,
            pay_year=data.pay_year,
            pay_month=data.pay_month,
            basic_salary=structure.basic_salary,
            allowances=allowances,
            deductions=deductions,
            bonus=data.bonus,
            net_salary=net_salary,
            currency=structure.currency,
            payment_status="processed",
            notes=data.notes,
            created_by=actor_id,
        )
        await self.records.create(record)
        await self.audit.log_action(
            user_id=actor_id,
            action="payroll.record_created",
            resource_type="salary_record",
            resource_id=str(record.id),
            details={
                "employee_id": str(data.employee_id),
                "period": f"{data.pay_year}-{data.pay_month:02d}",
                "net_salary": str(net_salary),
            },
            request_id=request_id,
        )
        await self.session.commit()
        return record

    async def generate_monthly_payroll(
        self,
        *,
        pay_year: int,
        pay_month: int,
        department_id: uuid.UUID | None,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> list[SalaryRecord]:
        active_employees = await self.employees.get_active_employees_for_payroll(department_id)
        created: list[SalaryRecord] = []

        for emp in active_employees:
            existing = await self.records.get_by_period(emp.id, pay_year, pay_month)
            if existing is not None:
                continue
            structure = await self.structures.get_by_employee_id(emp.id)
            if structure is None or not structure.is_active:
                continue

            allowances = structure.total_allowances
            deductions = structure.total_deductions
            net_salary = structure.basic_salary + allowances - deductions
            if net_salary < Decimal("0.00"):
                raise BusinessValidationError(
                    f"Computed net salary cannot be negative for employee {emp.id}"
                )
            record = SalaryRecord(
                employee_id=emp.id,
                pay_year=pay_year,
                pay_month=pay_month,
                basic_salary=structure.basic_salary,
                allowances=allowances,
                deductions=deductions,
                bonus=Decimal("0.00"),
                net_salary=net_salary,
                currency=structure.currency,
                payment_status="processed",
                created_by=actor_id,
            )
            self.session.add(record)
            await self.session.flush()
            created.append(record)

        await self.audit.log_action(
            user_id=actor_id,
            action="payroll.batch_generated",
            resource_type="salary_record",
            details={
                "pay_year": pay_year,
                "pay_month": pay_month,
                "generated_count": len(created),
            },
            request_id=request_id,
        )
        await self.session.commit()
        for rec in created:
            await self.session.refresh(rec)
        return created

    async def update_payment_status(
        self,
        *,
        record_id: uuid.UUID,
        data: SalaryRecordStatusUpdate,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> SalaryRecord:
        record = await self.records.get_by_id(record_id)
        if record is None:
            raise NotFoundError("Salary record not found")

        record.payment_status = data.payment_status
        if data.notes is not None:
            record.notes = data.notes
        if data.payment_status == "paid":
            record.paid_at = datetime.now(UTC)
            emp = await self.employees.get_by_id(record.employee_id)
            if emp is not None:
                notif = Notification(
                    user_id=emp.user_id,
                    title=f"Payroll Paid ({record.pay_year}-{record.pay_month:02d})",
                    message=(
                        f"Your salary of {record.currency} {record.net_salary} for "
                        f"{record.pay_year}-{record.pay_month:02d} has been marked as paid."
                    ),
                    notification_type="payroll",
                    channel="both",
                )
                self.session.add(notif)

        await self.audit.log_action(
            user_id=actor_id,
            action="payroll.status_updated",
            resource_type="salary_record",
            resource_id=str(record.id),
            details={"payment_status": data.payment_status},
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(record)
        return record

    async def get_salary_record(self, record_id: uuid.UUID) -> SalaryRecord:
        record = await self.records.get_by_id(record_id)
        if record is None:
            raise NotFoundError("Salary record not found")
        return record

    async def list_salary_records(
        self,
        *,
        offset: int,
        limit: int,
        employee_id: uuid.UUID | None = None,
        pay_year: int | None = None,
        pay_month: int | None = None,
        payment_status: str | None = None,
    ) -> tuple[list[SalaryRecord], int]:
        return await self.records.list_records(
            offset=offset,
            limit=limit,
            employee_id=employee_id,
            pay_year=pay_year,
            pay_month=pay_month,
            payment_status=payment_status,
        )
