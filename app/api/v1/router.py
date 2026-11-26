"""API v1 router aggregating all functional module routers."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    attendance,
    auth,
    departments,
    employees,
    health,
    leaves,
    notifications,
    payroll,
    performance,
    reports,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(employees.router)
api_router.include_router(departments.router)
api_router.include_router(attendance.router)
api_router.include_router(leaves.router)
api_router.include_router(payroll.router)
api_router.include_router(performance.router)
api_router.include_router(notifications.router)
api_router.include_router(reports.router)
api_router.include_router(admin.router)
