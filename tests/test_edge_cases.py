"""Additional integration tests for edge cases, rate limiting, and admin operations."""

from httpx import AsyncClient

from app.core.config import settings


async def test_admin_users_change_password_and_leave_cancel(client: AsyncClient, actors: dict):
    # Super admin lists users and updates custom role
    users_resp = await client.get("/api/v1/admin/users", headers=actors["super_admin"]["headers"])
    assert users_resp.status_code == 200
    assert users_resp.json()["total"] >= 4

    perms_resp = await client.get(
        "/api/v1/admin/permissions", headers=actors["super_admin"]["headers"]
    )
    assert perms_resp.status_code == 200
    assert len(perms_resp.json()) >= 25

    # Employee applies for leave and then cancels it
    apply_resp = await client.post(
        "/api/v1/leaves/requests",
        headers=actors["employee"]["headers"],
        json={
            "leave_type": "sick",
            "start_date": "2026-11-26",
            "end_date": "2026-11-26",
            "reason": "Doctor appointment",
        },
    )
    assert apply_resp.status_code == 201
    req_id = apply_resp.json()["id"]

    cancel_resp = await client.post(
        f"/api/v1/leaves/requests/{req_id}/cancel",
        headers=actors["employee"]["headers"],
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    # Change password for employee
    chg = await client.post(
        "/api/v1/auth/change-password",
        headers=actors["employee"]["headers"],
        json={"current_password": "Password!123", "new_password": "ChangedPass!999"},
    )
    assert chg.status_code == 200

    relogin = await client.post(
        "/api/v1/auth/login",
        json={"email": "employee@eems.example.com", "password": "ChangedPass!999"},
    )
    assert relogin.status_code == 200

    # Deactivate and reactivate user via admin endpoint
    deact = await client.patch(
        f"/api/v1/admin/users/{actors['employee']['user_id']}/status?is_active=false",
        headers=actors["super_admin"]["headers"],
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # Deactivated user login fails
    forb_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "employee@eems.example.com", "password": "ChangedPass!999"},
    )
    assert forb_login.status_code == 401

    react = await client.patch(
        f"/api/v1/admin/users/{actors['employee']['user_id']}/status?is_active=true",
        headers=actors["super_admin"]["headers"],
    )
    assert react.status_code == 200
    assert react.json()["is_active"] is True


async def test_rate_limiter_enforces_limit(client: AsyncClient, test_env, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    fake_redis = test_env["fake_redis"]
    # Simulate client hitting threshold directly via key count
    await fake_redis.set("ratelimit:127.0.0.1", settings.RATE_LIMIT_REQUESTS)
    resp = await client.get("/api/v1/employees")
    assert resp.status_code == 429
    assert resp.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
