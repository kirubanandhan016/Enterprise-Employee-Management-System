"""Department management service."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.models.department import Department
from app.repositories.employee_repo import DepartmentRepository, EmployeeRepository
from app.schemas.department import DepartmentCreate, DepartmentUpdate
from app.services.audit_service import AuditService


class DepartmentService:
    """Business logic for departments, managers, and employee department assignment."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.departments = DepartmentRepository(session)
        self.employees = EmployeeRepository(session)
        self.audit = AuditService(session)

    async def create_department(
        self,
        *,
        data: DepartmentCreate,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Department:
        code = data.code.upper().strip()
        if await self.departments.get_by_name_or_code(data.name.strip(), code):
            raise ConflictError("Department with this name or code already exists")

        if data.manager_id is not None:
            manager = await self.employees.get_by_id(data.manager_id)
            if manager is None or manager.status == "terminated":
                raise BusinessValidationError(
                    "Assigned manager employee does not exist or is inactive"
                )

        dept = Department(
            name=data.name.strip(),
            code=code,
            description=data.description,
            manager_id=data.manager_id,
        )
        await self.departments.create(dept)
        await self.audit.log_action(
            user_id=actor_id,
            action="department.created",
            resource_type="department",
            resource_id=str(dept.id),
            details={"name": dept.name, "code": dept.code},
            request_id=request_id,
        )
        await self.session.commit()
        return dept

    async def get_department(self, department_id: uuid.UUID) -> Department:
        dept = await self.departments.get_by_id(department_id)
        if dept is None:
            raise NotFoundError("Department not found")
        return dept

    async def list_departments(
        self,
        *,
        offset: int,
        limit: int,
        is_active: bool | None = None,
        search: str | None = None,
        sort_by: str = "name",
        sort_order: str = "asc",
    ) -> tuple[list[Department], int]:
        return await self.departments.list_departments(
            offset=offset,
            limit=limit,
            is_active=is_active,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    async def update_department(
        self,
        *,
        department_id: uuid.UUID,
        data: DepartmentUpdate,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Department:
        dept = await self.get_department(department_id)

        if data.name is not None:
            dept.name = data.name.strip()
        if data.code is not None:
            dept.code = data.code.upper().strip()
        if data.description is not None:
            dept.description = data.description
        if data.is_active is not None:
            dept.is_active = data.is_active
        if data.manager_id is not None:
            manager = await self.employees.get_by_id(data.manager_id)
            if manager is None or manager.status == "terminated":
                raise BusinessValidationError("Manager employee not found or terminated")
            dept.manager_id = data.manager_id

        await self.audit.log_action(
            user_id=actor_id,
            action="department.updated",
            resource_type="department",
            resource_id=str(dept.id),
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(dept)
        return dept

    async def assign_manager(
        self,
        *,
        department_id: uuid.UUID,
        manager_id: uuid.UUID,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Department:
        dept = await self.get_department(department_id)
        manager = await self.employees.get_by_id(manager_id)
        if manager is None or manager.status == "terminated":
            raise NotFoundError("Manager employee not found or terminated")

        dept.manager_id = manager.id
        if manager.department_id is None:
            manager.department_id = dept.id

        await self.audit.log_action(
            user_id=actor_id,
            action="department.manager_assigned",
            resource_type="department",
            resource_id=str(dept.id),
            details={"manager_id": str(manager_id)},
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(dept)
        return dept

    async def assign_employee(
        self,
        *,
        department_id: uuid.UUID,
        employee_id: uuid.UUID,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Department:
        dept = await self.get_department(department_id)
        if not dept.is_active:
            raise BusinessValidationError("Cannot assign employees to an inactive department")

        employee = await self.employees.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")

        employee.department_id = dept.id
        await self.audit.log_action(
            user_id=actor_id,
            action="department.employee_assigned",
            resource_type="department",
            resource_id=str(dept.id),
            details={"employee_id": str(employee_id)},
            request_id=request_id,
        )
        await self.session.commit()
        return dept
