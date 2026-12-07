"""Payroll structure, record generation, status update, and RBAC restriction tests."""

import uuid

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from app.schemas.payroll import SalaryStructureUpsert


async def test_payroll_workflow_and_role_restrictions(client: AsyncClient, actors: dict):
    emp_id = str(actors["employee"]["employee_id"])
    mgr_id = str(actors["manager"]["employee_id"])

    # Employee and Manager cannot create salary structures
    for actor_key in ("employee", "manager"):
        forb = await client.put(
            "/api/v1/payroll/structures",
            headers=actors[actor_key]["headers"],
            json={
                "employee_id": emp_id,
                "basic_salary": "5000.00",
                "effective_from": "2026-01-01",
            },
        )
        assert forb.status_code == 403

    # HR Admin sets employee salary structure
    struct_resp = await client.put(
        "/api/v1/payroll/structures",
        headers=actors["hr_admin"]["headers"],
        json={
            "employee_id": emp_id,
            "currency": "USD",
            "basic_salary": "6000.00",
            "housing_allowance": "1000.00",
            "transport_allowance": "300.00",
            "other_allowances": "200.00",
            "tax_deduction": "900.00",
            "insurance_deduction": "100.00",
            "other_deductions": "0.00",
            "effective_from": "2026-01-01",
        },
    )
    assert struct_resp.status_code == 200, struct_resp.text
    assert struct_resp.json()["total_allowances"] == "1500.00"
    assert struct_resp.json()["total_deductions"] == "1000.00"
    assert struct_resp.json()["net_salary"] == "6500.00"

    # Generate single payroll record with bonus
    rec_resp = await client.post(
        "/api/v1/payroll/records",
        headers=actors["hr_admin"]["headers"],
        json={
            "employee_id": emp_id,
            "pay_year": 2026,
            "pay_month": 10,
            "bonus": "500.00",
            "notes": "Q3 spot bonus",
        },
    )
    assert rec_resp.status_code == 201
    record_id = rec_resp.json()["id"]
    assert rec_resp.json()["net_salary"] == "7000.00"

    # Duplicate period rejected
    dup_rec = await client.post(
        "/api/v1/payroll/records",
        headers=actors["hr_admin"]["headers"],
        json={"employee_id": emp_id, "pay_year": 2026, "pay_month": 10},
    )
    assert dup_rec.status_code == 409

    # Batch generate payroll for November 2026
    batch_resp = await client.post(
        "/api/v1/payroll/generate",
        headers=actors["hr_admin"]["headers"],
        json={"pay_year": 2026, "pay_month": 11, "run_async": False},
    )
    assert batch_resp.status_code == 200
    assert batch_resp.json()["generated_count"] == 1

    # Mark October record paid -> creates notification
    paid_resp = await client.patch(
        f"/api/v1/payroll/records/{record_id}/status",
        headers=actors["hr_admin"]["headers"],
        json={"payment_status": "paid"},
    )
    assert paid_resp.status_code == 200
    assert paid_resp.json()["payment_status"] == "paid"
    assert paid_resp.json()["paid_at"] is not None

    # Employee can view own payslips, cannot view manager's salary structure
    own_records = await client.get("/api/v1/payroll/records", headers=actors["employee"]["headers"])
    assert own_records.status_code == 200
    assert own_records.json()["total"] == 2

    forb_other = await client.get(
        f"/api/v1/payroll/structures/{mgr_id}",
        headers=actors["employee"]["headers"],
    )
    assert forb_other.status_code == 403


def test_salary_structure_rejects_deductions_above_gross_salary():
    with pytest.raises(ValidationError):
        SalaryStructureUpsert(
            employee_id=uuid.uuid4(),
            basic_salary="1000.00",
            housing_allowance="100.00",
            tax_deduction="1200.00",
            effective_from="2026-01-01",
        )
