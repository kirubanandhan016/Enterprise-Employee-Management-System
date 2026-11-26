"""RBAC and Admin management service."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.models.rbac import Permission, Role
from app.models.user import User
from app.repositories.user_repo import RoleRepository, UserRepository
from app.services.audit_service import AuditService


class RBACService:
    """Manages roles, permissions, and user role assignments."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.roles = RoleRepository(session)
        self.users = UserRepository(session)
        self.audit = AuditService(session)

    async def list_roles(self) -> list[Role]:
        return await self.roles.list_roles()

    async def list_permissions(self) -> list[Permission]:
        return await self.roles.list_permissions()

    async def create_role(
        self,
        *,
        name: str,
        description: str,
        permission_codes: list[str],
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Role:
        if await self.roles.get_by_name(name):
            raise ConflictError(f"Role '{name}' already exists")

        perms = await self.roles.get_permissions_by_codes(permission_codes)
        if len(perms) != len(set(permission_codes)):
            found = {p.code for p in perms}
            missing = sorted(set(permission_codes) - found)
            raise BusinessValidationError(f"Unknown permission codes: {missing}")

        role = Role(name=name, description=description, is_system=False)
        await self.roles.create(role)
        await self.roles.set_role_permissions(role, perms)
        await self.audit.log_action(
            user_id=actor_id,
            action="rbac.role_created",
            resource_type="role",
            resource_id=str(role.id),
            details={"name": name, "permissions": permission_codes},
            request_id=request_id,
        )
        await self.session.commit()
        return await self.roles.get_with_permissions(role.id)  # type: ignore[return-value]

    async def update_role(
        self,
        *,
        role_id: uuid.UUID,
        description: str | None,
        permission_codes: list[str] | None,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> Role:
        role = await self.roles.get_with_permissions(role_id)
        if role is None:
            raise NotFoundError("Role not found")

        if description is not None:
            role.description = description
        if permission_codes is not None:
            perms = await self.roles.get_permissions_by_codes(permission_codes)
            if len(perms) != len(set(permission_codes)):
                found = {p.code for p in perms}
                missing = sorted(set(permission_codes) - found)
                raise BusinessValidationError(f"Unknown permission codes: {missing}")
            await self.roles.set_role_permissions(role, perms)

        await self.audit.log_action(
            user_id=actor_id,
            action="rbac.role_updated",
            resource_type="role",
            resource_id=str(role.id),
            details={"permission_codes": permission_codes},
            request_id=request_id,
        )
        await self.session.commit()
        return await self.roles.get_with_permissions(role.id)  # type: ignore[return-value]

    async def delete_role(
        self,
        *,
        role_id: uuid.UUID,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> None:
        role = await self.roles.get_with_permissions(role_id)
        if role is None:
            raise NotFoundError("Role not found")
        if role.is_system:
            raise BusinessValidationError("System roles cannot be deleted")

        await self.roles.delete(role)
        await self.audit.log_action(
            user_id=actor_id,
            action="rbac.role_deleted",
            resource_type="role",
            resource_id=str(role_id),
            details={"name": role.name},
            request_id=request_id,
        )
        await self.session.commit()

    async def assign_user_roles(
        self,
        *,
        target_user_id: uuid.UUID,
        role_names: list[str],
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> User:
        user = await self.users.get_with_rbac(target_user_id)
        if user is None:
            raise NotFoundError("User not found")

        resolved_roles: list[Role] = []
        for name in dict.fromkeys(role_names):
            role = await self.roles.get_by_name(name)
            if role is None:
                raise BusinessValidationError(f"Role '{name}' does not exist")
            resolved_roles.append(role)

        await self.roles.set_user_roles(user.id, resolved_roles, assigned_by=actor_id)
        await self.audit.log_action(
            user_id=actor_id,
            action="rbac.user_roles_updated",
            resource_type="user",
            resource_id=str(user.id),
            details={"roles": [r.name for r in resolved_roles]},
            request_id=request_id,
        )
        await self.session.commit()
        return await self.users.get_with_rbac(user.id)  # type: ignore[return-value]

    async def list_users(self, offset: int, limit: int) -> tuple[list[User], int]:
        return await self.users.list_users(offset, limit)

    async def set_user_active(
        self,
        *,
        target_user_id: uuid.UUID,
        is_active: bool,
        actor_id: uuid.UUID,
        request_id: str | None = None,
    ) -> User:
        user = await self.users.get_with_rbac(target_user_id)
        if user is None:
            raise NotFoundError("User not found")
        if user.id == actor_id and not is_active:
            raise BusinessValidationError("You cannot deactivate your own account")

        user.is_active = is_active
        await self.audit.log_action(
            user_id=actor_id,
            action="admin.user_status_changed",
            resource_type="user",
            resource_id=str(user.id),
            details={"is_active": is_active},
            request_id=request_id,
        )
        await self.session.commit()
        return user
