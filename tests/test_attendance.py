"""Attendance check-in, check-out, working hours, and history tests."""

from httpx import AsyncClient


async def test_attendance_checkin_checkout_and_history(client: AsyncClient, actors: dict):
    # Check in
    checkin = await client.post(
        "/api/v1/attendance/check-in",
        headers=actors["employee"]["headers"],
        json={"work_date": "2026-11-25", "status": "present", "notes": "Working from office"},
    )
    assert checkin.status_code == 201, checkin.text
    assert checkin.json()["check_out_time"] is None

    # Duplicate check-in for same day rejected
    dup = await client.post(
        "/api/v1/attendance/check-in",
        headers=actors["employee"]["headers"],
        json={"work_date": "2026-11-25"},
    )
    assert dup.status_code == 409

    # Check out
    checkout = await client.post(
        "/api/v1/attendance/check-out",
        headers=actors["employee"]["headers"],
        json={"work_date": "2026-11-25", "notes": "EOD"},
    )
    assert checkout.status_code == 200, checkout.text
    assert checkout.json()["check_out_time"] is not None
    assert float(checkout.json()["working_hours"]) >= 0.0

    # Duplicate check-out rejected
    dup_out = await client.post(
        "/api/v1/attendance/check-out",
        headers=actors["employee"]["headers"],
        json={"work_date": "2026-11-25"},
    )
    assert dup_out.status_code == 409

    # Employee sees own history
    history = await client.get(
        "/api/v1/attendance?start_date=2026-11-01&end_date=2026-11-30",
        headers=actors["employee"]["headers"],
    )
    assert history.status_code == 200
    assert history.json()["total"] == 1

    # Employee cannot check in for another employee
    forb = await client.post(
        "/api/v1/attendance/check-in",
        headers=actors["employee"]["headers"],
        json={"employee_id": str(actors["manager"]["employee_id"]), "work_date": "2026-11-24"},
    )
    assert forb.status_code == 403
