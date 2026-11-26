"""Background payroll processing Celery tasks."""

import uuid
from decimal import Decimal

from sqlalchemy import and_, select

from app.core.logging import get_logger
from app.db.session import SyncSessionLocal
from app.models.employee import Employee
from app.models.payroll import SalaryRecord, SalaryStructure
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(
    bind=True,
    name="app.tasks.payroll_tasks.generate_monthly_payroll_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def generate_monthly_payroll_task(
    self,
    *,
    pay_year: int,
    pay_month: int,
    department_id: str | None = None,
    actor_id: str | None = None,
) -> dict[str, int | str]:
    """Generate monthly salary records asynchronously for eligible active employees."""
    dept_uuid = uuid.UUID(department_id) if department_id else None
    actor_uuid = uuid.UUID(actor_id) if actor_id else None
    created_count = 0

    with SyncSessionLocal() as session:
        emp_stmt = select(Employee).where(Employee.status == "active")
        if dept_uuid is not None:
            emp_stmt = emp_stmt.where(Employee.department_id == dept_uuid)
        employees = list(session.scalars(emp_stmt).all())

        for emp in employees:
            existing = session.scalar(
                select(SalaryRecord).where(
                    and_(
                        SalaryRecord.employee_id == emp.id,
                        SalaryRecord.pay_year == pay_year,
                        SalaryRecord.pay_month == pay_month,
                    )
                )
            )
            if existing is not None:
                continue

            structure = session.scalar(
                select(SalaryStructure).where(SalaryStructure.employee_id == emp.id)
            )
            if structure is None or not structure.is_active:
                continue

            allowances = structure.total_allowances
            deductions = structure.total_deductions
            net_salary = max(Decimal("0.00"), structure.basic_salary + allowances - deductions)
            session.add(
                SalaryRecord(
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
                    created_by=actor_uuid,
                )
            )
            created_count += 1

        session.commit()

    logger.info(
        "payroll_batch_task_completed",
        pay_year=pay_year,
        pay_month=pay_month,
        generated_count=created_count,
    )
    return {
        "status": "completed",
        "pay_year": pay_year,
        "pay_month": pay_month,
        "generated_count": created_count,
    }
