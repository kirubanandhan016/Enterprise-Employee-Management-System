"""Database seeding for default RBAC roles, permissions, and initial superuser."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.models.rbac import Permission, Role, RolePermission, UserRole
from app.models.user import User

logger = get_logger(__name__)

DEFAULT_PERMISSIONS: list[tuple[str, str, str]] = [
    ("employees:read", "Read all employee profiles and documents", "employees"),
    ("employees:read_self", "Read own employee profile and documents", "employees"),
    ("employees:write", "Create and update employee profiles and documents", "employees"),
    ("employees:delete", "Deactivate or delete employees", "employees"),
    ("departments:read", "View departments and assignments", "departments"),
    ("departments:write", "Create, update, and manage department assignments", "departments"),
    ("attendance:read", "View attendance records across organization", "attendance"),
    ("attendance:read_self", "View own attendance history", "attendance"),
    ("attendance:write_self", "Check in and check out for own attendance", "attendance"),
    ("attendance:write", "Manage attendance records for employees", "attendance"),
    ("leaves:read", "View leave requests and balances", "leaves"),
    ("leaves:read_self", "View own leave requests and balances", "leaves"),
    ("leaves:write_self", "Apply for or cancel own leave requests", "leaves"),
    ("leaves:write", "Configure leave balances for employees", "leaves"),
    ("leaves:approve", "Approve or reject leave requests", "leaves"),
    ("payroll:read", "View all employee salary structures and payroll records", "payroll"),
    ("payroll:read_self", "View own salary structure and monthly payslips", "payroll"),
    ("payroll:write", "Create and update salary structures and process payroll", "payroll"),
    ("performance:read", "View employee performance reviews", "performance"),
    ("performance:read_self", "View own performance reviews", "performance"),
    ("performance:write", "Create and submit employee performance reviews", "performance"),
    ("performance:acknowledge", "Add comments and acknowledge own reviews", "performance"),
    ("notifications:read", "View notifications", "notifications"),
    ("notifications:write", "Send system notifications", "notifications"),
    ("reports:read", "Generate and view organizational reports", "reports"),
    ("admin:rbac", "Manage roles, permissions, and user role assignments", "admin"),
    ("admin:audit", "View system audit logs", "admin"),
]

ROLE_DEFINITIONS: dict[str, tuple[str, list[str]]] = {
    "super_admin": (
        "Full system administrator with unrestricted RBAC and operational access",
        [code for code, _, _ in DEFAULT_PERMISSIONS],
    ),
    "hr_admin": (
        "Human Resources administrator managing employees, payroll, leave, and reports",
        [
            "employees:read",
            "employees:read_self",
            "employees:write",
            "employees:delete",
            "departments:read",
            "departments:write",
            "attendance:read",
            "attendance:read_self",
            "attendance:write_self",
            "attendance:write",
            "leaves:read",
            "leaves:read_self",
            "leaves:write_self",
            "leaves:write",
            "leaves:approve",
            "payroll:read",
            "payroll:read_self",
            "payroll:write",
            "performance:read",
            "performance:read_self",
            "performance:write",
            "performance:acknowledge",
            "notifications:read",
            "notifications:write",
            "reports:read",
            "admin:audit",
        ],
    ),
    "manager": (
        "Department or team manager overseeing direct reports",
        [
            "employees:read",
            "employees:read_self",
            "departments:read",
            "attendance:read",
            "attendance:read_self",
            "attendance:write_self",
            "leaves:read",
            "leaves:read_self",
            "leaves:write_self",
            "leaves:approve",
            "payroll:read_self",
            "performance:read",
            "performance:read_self",
            "performance:write",
            "performance:acknowledge",
            "notifications:read",
            "reports:read",
        ],
    ),
    "employee": (
        "Standard employee self-service access",
        [
            "employees:read_self",
            "departments:read",
            "attendance:read_self",
            "attendance:write_self",
            "leaves:read_self",
            "leaves:write_self",
            "payroll:read_self",
            "performance:read_self",
            "performance:acknowledge",
            "notifications:read",
        ],
    ),
}


async def seed_rbac(session: AsyncSession) -> dict[str, Role]:
    """Idempotently seed default permissions, roles, and optional initial superuser."""
    existing_perms = {perm.code: perm for perm in (await session.scalars(select(Permission))).all()}
    for code, description, module in DEFAULT_PERMISSIONS:
        if code not in existing_perms:
            perm = Permission(code=code, description=description, module=module)
            session.add(perm)
            existing_perms[code] = perm
    await session.flush()

    existing_roles = {role.name: role for role in (await session.scalars(select(Role))).all()}
    for role_name, (description, perm_codes) in ROLE_DEFINITIONS.items():
        role = existing_roles.get(role_name)
        if role is None:
            role = Role(name=role_name, description=description, is_system=True)
            session.add(role)
            await session.flush()
            existing_roles[role_name] = role

        current_perm_ids = {
            rp.permission_id
            for rp in (
                await session.scalars(
                    select(RolePermission).where(RolePermission.role_id == role.id)
                )
            ).all()
        }
        for code in perm_codes:
            perm = existing_perms[code]
            if perm.id not in current_perm_ids:
                session.add(RolePermission(role_id=role.id, permission_id=perm.id))

    if settings.FIRST_SUPERUSER_EMAIL and settings.FIRST_SUPERUSER_PASSWORD:
        existing_admin = await session.scalar(
            select(User).where(User.email == settings.FIRST_SUPERUSER_EMAIL.lower())
        )
        if existing_admin is None:
            admin = User(
                email=settings.FIRST_SUPERUSER_EMAIL.lower(),
                hashed_password=hash_password(settings.FIRST_SUPERUSER_PASSWORD),
                full_name="System Administrator",
                is_active=True,
                is_verified=True,
                is_superuser=True,
            )
            session.add(admin)
            await session.flush()
            session.add(UserRole(user_id=admin.id, role_id=existing_roles["super_admin"].id))
            logger.info("seeded_initial_superuser", email=admin.email)

    await session.commit()
    return existing_roles
