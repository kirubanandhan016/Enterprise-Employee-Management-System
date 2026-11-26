"""Repositories for User, RBAC, RefreshToken, and PasswordResetToken."""

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.auth import PasswordResetToken, RefreshToken
from app.models.rbac import Permission, Role, RolePermission, UserRole
from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Data access for user accounts."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, User)

    async def get_by_email(self, email: str) -> User | None:
        stmt = (
            select(User)
            .where(User.email == email.lower())
            .options(
                selectinload(User.roles).selectinload(Role.permissions),
                selectinload(User.employee),
            )
        )
        return await self.session.scalar(stmt)

    async def get_with_rbac(self, user_id: uuid.UUID) -> User | None:
        stmt = (
            select(User)
            .where(User.id == user_id)
            .options(
                selectinload(User.roles).selectinload(Role.permissions),
                selectinload(User.employee),
            )
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(stmt)

    async def list_users(self, offset: int, limit: int) -> tuple[list[User], int]:
        stmt = select(User).options(selectinload(User.roles)).order_by(User.created_at.desc())
        return await self.count_and_fetch(stmt, offset, limit)


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    """Data access for refresh token rotation and revocation."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, RefreshToken)

    async def get_by_jti(self, jti: str) -> RefreshToken | None:
        return await self.session.scalar(select(RefreshToken).where(RefreshToken.jti == jti))

    async def revoke_family(self, token_family: str, revoked_at: datetime) -> None:
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.token_family == token_family,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        await self.session.execute(stmt)

    async def revoke_all_for_user(self, user_id: uuid.UUID, revoked_at: datetime) -> None:
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        await self.session.execute(stmt)


class PasswordResetRepository(BaseRepository[PasswordResetToken]):
    """Data access for password reset tokens."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, PasswordResetToken)

    async def get_by_hash(self, token_hash: str) -> PasswordResetToken | None:
        return await self.session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )


class RoleRepository(BaseRepository[Role]):
    """Data access for RBAC roles and permissions."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Role)

    async def get_by_name(self, name: str) -> Role | None:
        stmt = select(Role).where(Role.name == name).options(selectinload(Role.permissions))
        return await self.session.scalar(stmt)

    async def get_with_permissions(self, role_id: uuid.UUID) -> Role | None:
        stmt = (
            select(Role)
            .where(Role.id == role_id)
            .options(selectinload(Role.permissions))
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(stmt)

    async def list_roles(self) -> list[Role]:
        stmt = select(Role).options(selectinload(Role.permissions)).order_by(Role.name.asc())
        return list((await self.session.scalars(stmt)).all())

    async def list_permissions(self) -> list[Permission]:
        stmt = select(Permission).order_by(Permission.module.asc(), Permission.code.asc())
        return list((await self.session.scalars(stmt)).all())

    async def get_permissions_by_codes(self, codes: list[str]) -> list[Permission]:
        if not codes:
            return []
        stmt = select(Permission).where(Permission.code.in_(codes))
        return list((await self.session.scalars(stmt)).all())

    async def set_role_permissions(self, role: Role, permissions: list[Permission]) -> Role:
        existing = (
            await self.session.scalars(
                select(RolePermission).where(RolePermission.role_id == role.id)
            )
        ).all()
        for item in existing:
            await self.session.delete(item)
        await self.session.flush()
        for perm in permissions:
            self.session.add(RolePermission(role_id=role.id, permission_id=perm.id))
        await self.session.flush()
        await self.session.refresh(role, attribute_names=["permissions"])
        return role

    async def set_user_roles(
        self, user_id: uuid.UUID, roles: list[Role], assigned_by: uuid.UUID | None
    ) -> None:
        existing = (
            await self.session.scalars(select(UserRole).where(UserRole.user_id == user_id))
        ).all()
        for item in existing:
            await self.session.delete(item)
        await self.session.flush()
        for role in roles:
            self.session.add(UserRole(user_id=user_id, role_id=role.id, assigned_by=assigned_by))
        await self.session.flush()
