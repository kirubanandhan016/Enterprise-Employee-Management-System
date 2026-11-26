"""Employee management service: profiles, search, deactivation, and documents."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.core.security import generate_secure_token, hash_password
from app.models.employee import Employee, EmployeeDocument
from app.models.leave import LeaveBalance
from app.models.rbac import UserRole
from app.models.user import User
from app.repositories.employee_repo import (
    DepartmentRepository,
    EmployeeDocumentRepository,
    EmployeeRepository,
)
from app.repositories.user_repo import RoleRepository, UserRepository
from app.schemas.employee import EmployeeCreate, EmployeeUpdate
from app.services.audit_service import AuditService
from app.utils.storage import delete_stored_file, save_employee_document

DEFAULT_LEAVE_ENTITLEMENTS: dict[str, Decimal] = {
    "annual": Decimal("20.00"),
    "sick": Decimal("10.00"),
    "casual": Decimal("5.00"),
}


class EmployeeService:
    """Business logic for employee lifecycle and document uploads."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.employees = EmployeeRepository(session)
        self.documents = EmployeeDocumentRepository(session)
        self.departments = DepartmentRepository(session)
        self.users = UserRepository(session)
        self.roles = RoleRepository(session)
        self.audit = AuditService(session)

    async def create_employee(
        self,
        *,
        data: EmployeeCreate,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Employee:
        email = data.email.lower().strip()
        if await self.employees.get_by_email(email):
            raise ConflictError("An employee with this email already exists")
        if await self.employees.get_by_code(data.employee_code.strip()):
            raise ConflictError("An employee with this employee_code already exists")

        if data.department_id is not None:
            dept = await self.departments.get_by_id(data.department_id)
            if dept is None:
                raise BusinessValidationError("Department does not exist")
        if data.manager_id is not None:
            mgr = await self.employees.get_by_id(data.manager_id)
            if mgr is None:
                raise BusinessValidationError("Manager employee does not exist")

        existing_user = await self.users.get_by_email(email)
        if existing_user is not None:
            if existing_user.employee is not None:
                raise ConflictError("User already has an associated employee profile")
            user = existing_user
        else:
            raw_pwd = data.password or generate_secure_token(16)
            user = User(
                email=email,
                hashed_password=hash_password(raw_pwd),
                full_name=f"{data.first_name.strip()} {data.last_name.strip()}",
                is_active=True,
                is_verified=True,
            )
            self.session.add(user)
            await self.session.flush()

            role = await self.roles.get_by_name(data.role_name)
            if role is None:
                raise BusinessValidationError(f"Role '{data.role_name}' does not exist")
            self.session.add(UserRole(user_id=user.id, role_id=role.id, assigned_by=actor_id))

        employee = Employee(
            user_id=user.id,
            employee_code=data.employee_code.strip(),
            first_name=data.first_name.strip(),
            last_name=data.last_name.strip(),
            email=email,
            phone=data.phone,
            job_title=data.job_title.strip(),
            employment_type=data.employment_type,
            hire_date=data.hire_date,
            date_of_birth=data.date_of_birth,
            address=data.address,
            emergency_contact=data.emergency_contact,
            department_id=data.department_id,
            manager_id=data.manager_id,
        )
        await self.employees.create(employee)

        current_year = date.today().year
        for leave_type, total_days in DEFAULT_LEAVE_ENTITLEMENTS.items():
            self.session.add(
                LeaveBalance(
                    employee_id=employee.id,
                    leave_type=leave_type,
                    year=current_year,
                    total_days=total_days,
                )
            )

        await self.audit.log_action(
            user_id=actor_id,
            action="employee.created",
            resource_type="employee",
            resource_id=str(employee.id),
            details={"employee_code": employee.employee_code, "email": employee.email},
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(employee)
        return employee

    async def get_employee(self, employee_id: uuid.UUID) -> Employee:
        employee = await self.employees.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")
        return employee

    async def get_by_user_id(self, user_id: uuid.UUID) -> Employee:
        employee = await self.employees.get_by_user_id(user_id)
        if employee is None:
            raise NotFoundError("Employee profile not found for current user")
        return employee

    async def list_employees(
        self,
        *,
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
        return await self.employees.list_employees(
            offset=offset,
            limit=limit,
            search=search,
            department_id=department_id,
            manager_id=manager_id,
            status=status,
            employment_type=employment_type,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    async def update_employee(
        self,
        *,
        employee_id: uuid.UUID,
        data: EmployeeUpdate,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Employee:
        employee = await self.get_employee(employee_id)

        if (
            data.department_id is not None
            and await self.departments.get_by_id(data.department_id) is None
        ):
            raise BusinessValidationError("Department does not exist")
        if data.manager_id is not None:
            if data.manager_id == employee.id:
                raise BusinessValidationError("An employee cannot be their own manager")
            if await self.employees.get_by_id(data.manager_id) is None:
                raise BusinessValidationError("Manager employee does not exist")

        update_fields = data.model_dump(exclude_unset=True)
        for field, value in update_fields.items():
            setattr(employee, field, value)

        user = await self.users.get_by_id(employee.user_id)
        if user is not None:
            user.full_name = employee.full_name

        await self.audit.log_action(
            user_id=actor_id,
            action="employee.updated",
            resource_type="employee",
            resource_id=str(employee.id),
            details={"updated_fields": sorted(update_fields.keys())},
            request_id=request_id,
        )
        await self.session.commit()
        await self.session.refresh(employee)
        return employee

    async def deactivate_employee(
        self,
        *,
        employee_id: uuid.UUID,
        actor_id: uuid.UUID,
        hard_delete: bool = False,
        request_id: str | None = None,
    ) -> None:
        employee = await self.get_employee(employee_id)
        if employee.user_id == actor_id:
            raise BusinessValidationError(
                "You cannot deactivate or delete your own employee profile"
            )

        if hard_delete:
            docs = await self.documents.list_for_employee(employee.id)
            for doc in docs:
                delete_stored_file(doc.file_path)
            await self.employees.delete(employee)
            action = "employee.deleted"
        else:
            employee.status = "terminated"
            employee.termination_date = employee.termination_date or datetime.now(UTC).date()
            user = await self.users.get_by_id(employee.user_id)
            if user is not None:
                user.is_active = False
            action = "employee.deactivated"

        await self.audit.log_action(
            user_id=actor_id,
            action=action,
            resource_type="employee",
            resource_id=str(employee_id),
            request_id=request_id,
        )
        await self.session.commit()

    async def upload_document(
        self,
        *,
        employee_id: uuid.UUID,
        title: str,
        document_type: str,
        filename: str,
        content_type: str,
        content: bytes,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> EmployeeDocument:
        await self.get_employee(employee_id)
        safe_name, relative_path = save_employee_document(employee_id, filename, content)
        doc = EmployeeDocument(
            employee_id=employee_id,
            title=title.strip(),
            document_type=document_type,
            file_name=safe_name,
            file_path=relative_path,
            content_type=content_type or "application/octet-stream",
            file_size=len(content),
            uploaded_by=actor_id,
        )
        await self.documents.create(doc)
        await self.audit.log_action(
            user_id=actor_id,
            action="employee.document_uploaded",
            resource_type="employee_document",
            resource_id=str(doc.id),
            details={"employee_id": str(employee_id), "file_name": safe_name},
            request_id=request_id,
        )
        await self.session.commit()
        return doc

    async def list_documents(self, employee_id: uuid.UUID) -> list[EmployeeDocument]:
        await self.get_employee(employee_id)
        return await self.documents.list_for_employee(employee_id)

    async def delete_document(
        self,
        *,
        employee_id: uuid.UUID,
        document_id: uuid.UUID,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> None:
        doc = await self.documents.get_by_id(document_id)
        if doc is None or doc.employee_id != employee_id:
            raise NotFoundError("Employee document not found")

        delete_stored_file(doc.file_path)
        await self.documents.delete(doc)
        await self.audit.log_action(
            user_id=actor_id,
            action="employee.document_deleted",
            resource_type="employee_document",
            resource_id=str(document_id),
            details={"employee_id": str(employee_id)},
            request_id=request_id,
        )
        await self.session.commit()
