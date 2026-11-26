"""Repositories for Employees, EmployeeDocuments, and Departments."""

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.department import Department
from app.models.employee import Employee, EmployeeDocument
from app.repositories.base import BaseRepository


class DepartmentRepository(BaseRepository[Department]):
    """Data access for departments."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Department)

    async def get_by_name_or_code(self, name: str, code: str) -> Department | None:
        stmt = select(Department).where(or_(Department.name == name, Department.code == code))
        return await self.session.scalar(stmt)

    async def list_departments(
        self,
        offset: int,
        limit: int,
        is_active: bool | None = None,
        search: str | None = None,
        sort_by: str = "name",
        sort_order: str = "asc",
    ) -> tuple[list[Department], int]:
        stmt = select(Department)
        if is_active is not None:
            stmt = stmt.where(Department.is_active == is_active)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Department.name.ilike(pattern),
                    Department.code.ilike(pattern),
                )
            )
        sortable = {
            "name": Department.name,
            "code": Department.code,
            "created_at": Department.created_at,
        }
        stmt = self.apply_sorting(stmt, sortable, sort_by, sort_order, Department.name)
        return await self.count_and_fetch(stmt, offset, limit)


class EmployeeRepository(BaseRepository[Employee]):
    """Data access for employees with search, filtering, and sorting."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Employee)

    async def get_by_email(self, email: str) -> Employee | None:
        return await self.session.scalar(select(Employee).where(Employee.email == email.lower()))

    async def get_by_code(self, code: str) -> Employee | None:
        return await self.session.scalar(select(Employee).where(Employee.employee_code == code))

    async def get_by_user_id(self, user_id: uuid.UUID) -> Employee | None:
        return await self.session.scalar(select(Employee).where(Employee.user_id == user_id))

    async def list_employees(
        self,
        offset: int,
        limit: int,
        search: str | None = None,
        department_id: uuid.UUID | None = None,
        manager_id: uuid.UUID | None = None,
        status: str | None = None,
        employment_type: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> tuple[list[Employee], int]:
        stmt = select(Employee)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Employee.first_name.ilike(pattern),
                    Employee.last_name.ilike(pattern),
                    Employee.email.ilike(pattern),
                    Employee.employee_code.ilike(pattern),
                    Employee.job_title.ilike(pattern),
                )
            )
        if department_id is not None:
            stmt = stmt.where(Employee.department_id == department_id)
        if manager_id is not None:
            stmt = stmt.where(Employee.manager_id == manager_id)
        if status is not None:
            stmt = stmt.where(Employee.status == status)
        if employment_type is not None:
            stmt = stmt.where(Employee.employment_type == employment_type)

        sortable = {
            "first_name": Employee.first_name,
            "last_name": Employee.last_name,
            "email": Employee.email,
            "employee_code": Employee.employee_code,
            "hire_date": Employee.hire_date,
            "status": Employee.status,
            "created_at": Employee.created_at,
        }
        stmt = self.apply_sorting(stmt, sortable, sort_by, sort_order, Employee.created_at)
        return await self.count_and_fetch(stmt, offset, limit)

    async def get_active_employees_for_payroll(
        self, department_id: uuid.UUID | None = None
    ) -> list[Employee]:
        stmt = select(Employee).where(Employee.status == "active")
        if department_id is not None:
            stmt = stmt.where(Employee.department_id == department_id)
        return list((await self.session.scalars(stmt)).all())

    async def get_report_counts(self) -> dict:
        status_rows = (
            await self.session.execute(
                select(Employee.status, func.count(Employee.id)).group_by(Employee.status)
            )
        ).all()
        type_rows = (
            await self.session.execute(
                select(Employee.employment_type, func.count(Employee.id)).group_by(
                    Employee.employment_type
                )
            )
        ).all()
        dept_rows = (
            await self.session.execute(
                select(
                    Department.id,
                    Department.name,
                    func.count(Employee.id),
                )
                .select_from(Employee)
                .outerjoin(Department, Employee.department_id == Department.id)
                .group_by(Department.id, Department.name)
            )
        ).all()
        return {
            "by_status": {row[0]: int(row[1]) for row in status_rows},
            "by_type": {row[0]: int(row[1]) for row in type_rows},
            "by_department": [
                {
                    "department_id": row[0],
                    "department_name": row[1] or "Unassigned",
                    "employee_count": int(row[2]),
                }
                for row in dept_rows
            ],
        }


class EmployeeDocumentRepository(BaseRepository[EmployeeDocument]):
    """Data access for employee documents."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, EmployeeDocument)

    async def list_for_employee(self, employee_id: uuid.UUID) -> list[EmployeeDocument]:
        stmt = (
            select(EmployeeDocument)
            .where(EmployeeDocument.employee_id == employee_id)
            .order_by(EmployeeDocument.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())
