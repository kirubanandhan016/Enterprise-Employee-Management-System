"""Employee CRUD, search, filtering, deactivation, and document upload tests."""

from httpx import AsyncClient


async def test_employee_crud_search_and_documents(client: AsyncClient, actors: dict):
    # Employee role cannot create another employee
    forbidden_create = await client.post(
        "/api/v1/employees",
        headers=actors["employee"]["headers"],
        json={
            "employee_code": "EMP-9999",
            "first_name": "Unauthorized",
            "last_name": "User",
            "email": "unauth@eems.example.com",
            "job_title": "Tester",
            "hire_date": "2026-01-10",
        },
    )
    assert forbidden_create.status_code == 403

    # HR Admin creates a new employee
    create_resp = await client.post(
        "/api/v1/employees",
        headers=actors["hr_admin"]["headers"],
        json={
            "employee_code": "EMP-0100",
            "first_name": "Alice",
            "last_name": "Wonder",
            "email": "alice.wonder@eems.example.com",
            "job_title": "Senior Backend Engineer",
            "employment_type": "full_time",
            "hire_date": "2026-02-01",
            "manager_id": str(actors["manager"]["employee_id"]),
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    emp_id = create_resp.json()["id"]

    # Search by keyword
    search_resp = await client.get(
        "/api/v1/employees?search=Alice&sort_by=first_name&sort_order=asc",
        headers=actors["hr_admin"]["headers"],
    )
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] == 1
    assert search_resp.json()["items"][0]["employee_code"] == "EMP-0100"

    # Standard employee cannot view Alice's profile
    forbidden_view = await client.get(
        f"/api/v1/employees/{emp_id}",
        headers=actors["employee"]["headers"],
    )
    assert forbidden_view.status_code == 403

    # Standard employee can view own profile
    self_view = await client.get(
        "/api/v1/employees/me",
        headers=actors["employee"]["headers"],
    )
    assert self_view.status_code == 200
    assert self_view.json()["email"] == "employee@eems.example.com"

    # Update employee
    patch_resp = await client.patch(
        f"/api/v1/employees/{emp_id}",
        headers=actors["hr_admin"]["headers"],
        json={"job_title": "Staff Backend Engineer"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["job_title"] == "Staff Backend Engineer"

    # Upload document
    upload_resp = await client.post(
        f"/api/v1/employees/{emp_id}/documents",
        headers=actors["hr_admin"]["headers"],
        data={"title": "Employment Contract", "document_type": "contract"},
        files={"file": ("contract.pdf", b"%PDF-1.4 sample contract bytes", "application/pdf")},
    )
    assert upload_resp.status_code == 201, upload_resp.text
    doc_id = upload_resp.json()["id"]

    list_docs = await client.get(
        f"/api/v1/employees/{emp_id}/documents",
        headers=actors["hr_admin"]["headers"],
    )
    assert list_docs.status_code == 200
    assert len(list_docs.json()) == 1

    del_doc = await client.delete(
        f"/api/v1/employees/{emp_id}/documents/{doc_id}",
        headers=actors["hr_admin"]["headers"],
    )
    assert del_doc.status_code == 200

    # Soft deactivate employee
    deact_resp = await client.delete(
        f"/api/v1/employees/{emp_id}",
        headers=actors["hr_admin"]["headers"],
    )
    assert deact_resp.status_code == 200

    after_deact = await client.get(
        f"/api/v1/employees/{emp_id}",
        headers=actors["hr_admin"]["headers"],
    )
    assert after_deact.json()["status"] == "terminated"
