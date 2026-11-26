"""Export all ORM models so Alembic and SQLAlchemy metadata discover them cleanly."""

from app.models.attendance import Attendance
from app.models.audit import AuditLog
from app.models.auth import PasswordResetToken, RefreshToken
from app.models.department import Department
from app.models.employee import Employee, EmployeeDocument
from app.models.leave import LeaveBalance, LeaveRequest
from app.models.notification import Notification
from app.models.payroll import SalaryRecord, SalaryStructure
from app.models.performance import PerformanceReview
from app.models.rbac import Permission, Role, RolePermission, UserRole
from app.models.user import User

__all__ = [
    "Attendance",
    "AuditLog",
    "Department",
    "Employee",
    "EmployeeDocument",
    "LeaveBalance",
    "LeaveRequest",
    "Notification",
    "PasswordResetToken",
    "PerformanceReview",
    "Permission",
    "RefreshToken",
    "Role",
    "RolePermission",
    "SalaryRecord",
    "SalaryStructure",
    "User",
    "UserRole",
]
