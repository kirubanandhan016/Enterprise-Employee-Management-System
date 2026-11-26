"""RBAC role and permission schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseSchema


class PermissionResponse(ORMBaseSchema):
    """RBAC permission representation."""

    id: uuid.UUID
    code: str
    description: str
    module: str


class RoleCreate(BaseModel):
    """Create a custom role."""

    name: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    description: str = Field(default="", max_length=255)
    permission_codes: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    """Update role metadata or permissions."""

    description: str | None = Field(default=None, max_length=255)
    permission_codes: list[str] | None = None


class RoleResponse(ORMBaseSchema):
    """Role details with attached permissions."""

    id: uuid.UUID
    name: str
    description: str
    is_system: bool
    permissions: list[PermissionResponse]
    created_at: datetime


class AssignUserRolesRequest(BaseModel):
    """Assign role names to a user (replaces or adds roles)."""

    role_names: list[str] = Field(min_length=1)


class UserWithRolesResponse(ORMBaseSchema):
    """User summary with assigned roles."""

    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    roles: list[str]
