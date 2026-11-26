"""Leave application, balance tracking, approval/rejection, and notifications tests."""

from httpx import AsyncClient


async def test_leave_apply_approve_reject_and_balance_updates(client: AsyncClient, actors: dict):
    emp_id = str(actors["employee"]["employee_id"])
    year = 2026

    # Ensure balance exists for 2026
    bal_set = await client.put(
        "/api/v1/leaves/balances",
        headers=actors["hr_admin"]["headers"],
        json={
            "employee_id": emp_id,
            "leave_type": "annual",
            "year": year,
            "total_days": "20.00",
        },
    )
    assert bal_set.status_code == 200

    # Apply for 3 business days (Wed Nov 18 - Fri Nov 20, 2026)
    apply_resp = await client.post(
        "/api/v1/leaves/requests",
        headers=actors["employee"]["headers"],
        json={
            "leave_type": "annual",
            "start_date": "2026-11-18",
            "end_date": "2026-11-20",
            "reason": "Family vacation",
        },
    )
    assert apply_resp.status_code == 201, apply_resp.text
    leave_id = apply_resp.json()["id"]
    assert apply_resp.json()["total_days"] == "3.00"
    assert apply_resp.json()["status"] == "pending"

    # Overlapping request rejected
    overlap = await client.post(
        "/api/v1/leaves/requests",
        headers=actors["employee"]["headers"],
        json={
            "leave_type": "annual",
            "start_date": "2026-11-19",
            "end_date": "2026-11-21",
            "reason": "Overlap",
        },
    )
    assert overlap.status_code == 409

    # Balance reflects pending days
    bal_check = await client.get(
        f"/api/v1/leaves/balances?year={year}",
        headers=actors["employee"]["headers"],
    )
    annual = next(b for b in bal_check.json() if b["leave_type"] == "annual")
    assert annual["pending_days"] == "3.00"
    assert annual["available_days"] == "17.00"

    # Employee cannot approve leave
    forb_approve = await client.post(
        f"/api/v1/leaves/requests/{leave_id}/approve",
        headers=actors["employee"]["headers"],
        json={"comments": "Self approve"},
    )
    assert forb_approve.status_code == 403

    # Manager approves leave
    approve_resp = await client.post(
        f"/api/v1/leaves/requests/{leave_id}/approve",
        headers=actors["manager"]["headers"],
        json={"comments": "Approved, enjoy!"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    # Balance moves pending -> used
    bal_after = await client.get(
        f"/api/v1/leaves/balances?year={year}",
        headers=actors["employee"]["headers"],
    )
    annual_after = next(b for b in bal_after.json() if b["leave_type"] == "annual")
    assert annual_after["pending_days"] == "0.00"
    assert annual_after["used_days"] == "3.00"
    assert annual_after["available_days"] == "17.00"

    # Employee received in-app leave notification
    notifs = await client.get("/api/v1/notifications", headers=actors["employee"]["headers"])
    assert notifs.status_code == 200
    assert notifs.json()["total"] >= 1
    assert "Approved" in notifs.json()["items"][0]["title"]

    # Apply again and reject -> balance restored
    apply_2 = await client.post(
        "/api/v1/leaves/requests",
        headers=actors["employee"]["headers"],
        json={
            "leave_type": "annual",
            "start_date": "2026-12-01",
            "end_date": "2026-12-02",
            "reason": "Personal time",
        },
    )
    assert apply_2.status_code == 201
    leave_2_id = apply_2.json()["id"]

    reject_resp = await client.post(
        f"/api/v1/leaves/requests/{leave_2_id}/reject",
        headers=actors["manager"]["headers"],
        json={"comments": "Sprint release week"},
    )
    assert reject_resp.status_code == 200
    assert reject_resp.json()["status"] == "rejected"

    bal_final = await client.get(
        f"/api/v1/leaves/balances?year={year}",
        headers=actors["employee"]["headers"],
    )
    annual_final = next(b for b in bal_final.json() if b["leave_type"] == "annual")
    assert annual_final["available_days"] == "17.00"
