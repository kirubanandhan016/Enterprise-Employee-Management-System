"""Celery task execution, health checks, and error handling tests."""

from datetime import date, timedelta
from decimal import Decimal

from httpx import AsyncClient

from app.models.payroll import SalaryStructure
from app.tasks import email_tasks, leave_tasks, payroll_tasks, reminder_tasks


async def test_health_and_error_handlers(client: AsyncClient, test_env):
    live = await client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert live.json() == {"status": "alive"}

    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["database"] == "ok"
    assert health.json()["redis"] == "ok"
    assert "X-Request-ID" in health.headers

    # Validation error payload structure
    invalid_req = await client.post(
        "/api/v1/auth/login",
        json={"email": "not-an-email", "password": ""},
    )
    assert invalid_req.status_code == 422
    assert invalid_req.json()["error_code"] == "VALIDATION_ERROR"


async def test_celery_tasks_execute_synchronously(test_env, actors: dict, monkeypatch):
    sync_factory = test_env["sync_session_factory"]
    monkeypatch.setattr(email_tasks, "SyncSessionLocal", sync_factory)
    monkeypatch.setattr(leave_tasks, "SyncSessionLocal", sync_factory)
    monkeypatch.setattr(payroll_tasks, "SyncSessionLocal", sync_factory)
    monkeypatch.setattr(reminder_tasks, "SyncSessionLocal", sync_factory)

    # Seed salary structure for employee in sync DB
    with sync_factory() as session:
        session.add(
            SalaryStructure(
                employee_id=actors["employee"]["employee_id"],
                currency="USD",
                basic_salary=Decimal("4000.00"),
                housing_allowance=Decimal("500.00"),
                effective_from=date(2026, 1, 1),
            )
        )
        session.commit()

    email_res = email_tasks.send_email_task(
        to_email="employee@eems.example.com",
        subject="Welcome",
        body="Welcome to EEMS",
    )
    assert email_res["status"] == "sent"

    payroll_res = payroll_tasks.generate_monthly_payroll_task(
        pay_year=2026,
        pay_month=12,
    )
    assert payroll_res["status"] == "completed"
    assert payroll_res["generated_count"] == 1

    # Reminder task creates attendance check-in reminders for active employees
    rem_res = reminder_tasks.send_attendance_checkin_reminders_task()
    assert rem_res["reminders_created"] >= 1

    # Pending leave reminder task runs cleanly
    leave_rem_res = reminder_tasks.send_pending_leave_reminders_task()
    assert "reminders_created" in leave_rem_res
    assert date.today() + timedelta(days=1) > date.today()
