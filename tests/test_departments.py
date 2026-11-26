"""Department management tests."""

from httpx import AsyncClient


async def test_department_crud_manager_and_employee_assignment(client: AsyncClient, actors: dict):
    # Standard employee cannot create department
    forb = await client.post(
        "/api/v1/departments",
        headers=actors["employee"]["headers"],
        json={"name": "Finance", "code": "FIN"},
    )
    assert forb.status_code == 403

    # HR Admin creates Engineering department
    create_resp = await client.post(
        "/api/v1/departments",
        headers=actors["hr_admin"]["headers"],
        json={
            "name": "Engineering",
            "code": "ENG",
            "description": "Platform and Product Engineering",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    dept_id = create_resp.json()["id"]

    # Duplicate code/name fails with 409
    dup = await client.post(
        "/api/v1/departments",
        headers=actors["hr_admin"]["headers"],
        json={"name": "Engineering", "code": "ENG"},
    )
    assert dup.status_code == 409

    # Assign manager
    assign_mgr = await client.post(
        f"/api/v1/departments/{dept_id}/manager",
        headers=actors["hr_admin"]["headers"],
        json={"manager_id": str(actors["manager"]["employee_id"])},
    )
    assert assign_mgr.status_code == 200
    assert assign_mgr.json()["manager_id"] == str(actors["manager"]["employee_id"])

    # Assign employee to department
    assign_emp = await client.post(
        f"/api/v1/departments/{dept_id}/employees",
        headers=actors["hr_admin"]["headers"],
        json={"employee_id": str(actors["employee"]["employee_id"])},
    )
    assert assign_emp.status_code == 200

    # Verify employee record reflects department
    emp_profile = await client.get(
        "/api/v1/employees/me",
        headers=actors["employee"]["headers"],
    )
    assert emp_profile.status_code == 200
    assert emp_profile.json()["department_id"] == dept_id

    # Update department
    upd = await client.patch(
        f"/api/v1/departments/{dept_id}",
        headers=actors["hr_admin"]["headers"],
        json={"description": "Core Engineering Division"},
    )
    assert upd.status_code == 200
    assert upd.json()["description"] == "Core Engineering Division"

    # List departments
    listed = await client.get(
        "/api/v1/departments?search=ENG",
        headers=actors["employee"]["headers"],
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
