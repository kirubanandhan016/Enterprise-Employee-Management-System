"""Notifications, organizational reports, and audit logs tests."""

from httpx import AsyncClient


async def test_notifications_reports_and_audit_logs(client: AsyncClient, actors: dict):
    # HR Admin sends a notification to employee
    notif_resp = await client.post(
        "/api/v1/notifications",
        headers=actors["hr_admin"]["headers"],
        json={
            "user_id": str(actors["employee"]["user_id"]),
            "title": "Annual Policy Update",
            "message": "Please review the updated 2027 handbook.",
            "notification_type": "system",
            "channel": "in_app",
        },
    )
    assert notif_resp.status_code == 201
    notif_id = notif_resp.json()["id"]

    # Employee reads and marks notification as read
    mark_read = await client.patch(
        f"/api/v1/notifications/{notif_id}/read",
        headers=actors["employee"]["headers"],
    )
    assert mark_read.status_code == 200
    assert mark_read.json()["is_read"] is True

    # Reports: employee report, attendance report, leave report, payroll report
    emp_rep = await client.get("/api/v1/reports/employees", headers=actors["hr_admin"]["headers"])
    assert emp_rep.status_code == 200
    assert emp_rep.json()["total_employees"] >= 4

    att_rep = await client.get(
        "/api/v1/reports/attendance?start_date=2026-01-01&end_date=2026-12-31",
        headers=actors["hr_admin"]["headers"],
    )
    assert att_rep.status_code == 200

    leave_rep = await client.get(
        "/api/v1/reports/leaves?year=2026",
        headers=actors["hr_admin"]["headers"],
    )
    assert leave_rep.status_code == 200

    # Manager has reports:read but NOT payroll:read -> payroll report forbidden
    mgr_payroll_rep = await client.get(
        "/api/v1/reports/payroll?pay_year=2026",
        headers=actors["manager"]["headers"],
    )
    assert mgr_payroll_rep.status_code == 403

    hr_payroll_rep = await client.get(
        "/api/v1/reports/payroll?pay_year=2026",
        headers=actors["hr_admin"]["headers"],
    )
    assert hr_payroll_rep.status_code == 200

    # Audit logs accessible to HR Admin / Super Admin, forbidden to employee
    emp_audit = await client.get(
        "/api/v1/admin/audit-logs",
        headers=actors["employee"]["headers"],
    )
    assert emp_audit.status_code == 403

    hr_audit = await client.get(
        "/api/v1/admin/audit-logs",
        headers=actors["hr_admin"]["headers"],
    )
    assert hr_audit.status_code == 200
    assert hr_audit.json()["total"] >= 1
