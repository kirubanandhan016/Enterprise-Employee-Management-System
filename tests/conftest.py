"""Pytest fixtures for isolated async API, DB, Redis, and Celery testing."""

import uuid
from collections.abc import AsyncGenerator
from datetime import date
from decimal import Decimal

import pytest
from fakeredis import aioredis as fakeredis_aioredis
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.rate_limiter import set_redis_client
from app.core.security import hash_password
from app.db.base import Base
from app.db.init_db import seed_rbac
from app.db.session import get_db
from app.main import create_app
from app.models.employee import Employee
from app.models.leave import LeaveBalance
from app.models.rbac import UserRole
from app.models.user import User


@pytest.fixture
async def test_env(tmp_path):
    """Create isolated async + sync SQLite databases, upload directory, and FakeRedis."""
    db_file = tmp_path / "test_eems.db"
    async_url = f"sqlite+aiosqlite:///{db_file}"
    sync_url = f"sqlite:///{db_file}"

    async_engine = create_async_engine(async_url, echo=False)
    sync_engine = create_engine(sync_url, echo=False)

    async_session_factory = async_sessionmaker(
        bind=async_engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    sync_session_factory = sessionmaker(bind=sync_engine, expire_on_commit=False, autoflush=False)

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as session:
        await seed_rbac(session)

    fake_redis = fakeredis_aioredis.FakeRedis(decode_responses=True)
    set_redis_client(fake_redis)

    original_upload_dir = settings.UPLOAD_DIR
    settings.UPLOAD_DIR = str(tmp_path / "uploads")

    yield {
        "async_engine": async_engine,
        "async_session_factory": async_session_factory,
        "sync_session_factory": sync_session_factory,
        "fake_redis": fake_redis,
        "tmp_path": tmp_path,
    }

    settings.UPLOAD_DIR = original_upload_dir
    await fake_redis.aclose()
    set_redis_client(None)
    await async_engine.dispose()
    sync_engine.dispose()


@pytest.fixture
async def db_session(test_env) -> AsyncGenerator[AsyncSession, None]:
    """Yield an isolated database session."""
    async with test_env["async_session_factory"]() as session:
        yield session


@pytest.fixture
async def client(test_env) -> AsyncGenerator[AsyncClient, None]:
    """Return an HTTPX AsyncClient wired to the FastAPI app with test DB dependency override."""
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with test_env["async_session_factory"]() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client


async def _create_user_with_employee(
    session: AsyncSession,
    roles: dict,
    *,
    email: str,
    password: str,
    role_name: str,
    employee_code: str | None = None,
    first_name: str = "Test",
    last_name: str = "User",
    job_title: str = "Engineer",
) -> tuple[User, Employee | None]:
    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name=f"{first_name} {last_name}",
        is_active=True,
        is_verified=True,
        is_superuser=(role_name == "super_admin"),
    )
    session.add(user)
    await session.flush()
    session.add(UserRole(user_id=user.id, role_id=roles[role_name].id))

    employee = None
    if employee_code is not None:
        employee = Employee(
            user_id=user.id,
            employee_code=employee_code,
            first_name=first_name,
            last_name=last_name,
            email=email,
            job_title=job_title,
            employment_type="full_time",
            status="active",
            hire_date=date(2025, 1, 15),
        )
        session.add(employee)
        await session.flush()
        current_year = date.today().year
        for ltype, total in [("annual", Decimal("20.00")), ("sick", Decimal("10.00"))]:
            session.add(
                LeaveBalance(
                    employee_id=employee.id,
                    leave_type=ltype,
                    year=current_year,
                    total_days=total,
                )
            )

    await session.flush()
    return user, employee


async def _login_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def actors(test_env, client: AsyncClient) -> dict:
    """Provision super_admin, hr_admin, manager, and employee actors with auth headers."""
    async with test_env["async_session_factory"]() as session:
        roles = await seed_rbac(session)
        super_user, super_emp = await _create_user_with_employee(
            session,
            roles,
            email="superadmin@eems.example.com",
            password="Password!123",
            role_name="super_admin",
            employee_code="EMP-0001",
            first_name="Super",
            last_name="Admin",
            job_title="CTO",
        )
        hr_user, hr_emp = await _create_user_with_employee(
            session,
            roles,
            email="hradmin@eems.example.com",
            password="Password!123",
            role_name="hr_admin",
            employee_code="EMP-0002",
            first_name="Hannah",
            last_name="HR",
            job_title="HR Director",
        )
        mgr_user, mgr_emp = await _create_user_with_employee(
            session,
            roles,
            email="manager@eems.example.com",
            password="Password!123",
            role_name="manager",
            employee_code="EMP-0003",
            first_name="Marcus",
            last_name="Manager",
            job_title="Engineering Manager",
        )
        emp_user, emp_emp = await _create_user_with_employee(
            session,
            roles,
            email="employee@eems.example.com",
            password="Password!123",
            role_name="employee",
            employee_code="EMP-0004",
            first_name="Elena",
            last_name="Employee",
            job_title="Software Engineer",
        )
        emp_emp.manager_id = mgr_emp.id
        await session.commit()

    return {
        "super_admin": {
            "user_id": super_user.id,
            "employee_id": super_emp.id,
            "email": super_user.email,
            "headers": await _login_headers(client, "superadmin@eems.example.com", "Password!123"),
        },
        "hr_admin": {
            "user_id": hr_user.id,
            "employee_id": hr_emp.id,
            "email": hr_user.email,
            "headers": await _login_headers(client, "hradmin@eems.example.com", "Password!123"),
        },
        "manager": {
            "user_id": mgr_user.id,
            "employee_id": mgr_emp.id,
            "email": mgr_user.email,
            "headers": await _login_headers(client, "manager@eems.example.com", "Password!123"),
        },
        "employee": {
            "user_id": emp_user.id,
            "employee_id": emp_emp.id,
            "email": emp_user.email,
            "headers": await _login_headers(client, "employee@eems.example.com", "Password!123"),
        },
        "random_uuid": str(uuid.uuid4()),
    }
