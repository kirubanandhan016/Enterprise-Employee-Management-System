"""RBAC and admin authorization tests."""

from httpx import AsyncClient


async def test_rbac_role_management_and_restrictions(client: AsyncClient, actors: dict):
    # Employee cannot access admin endpoints
    emp_resp = await client.get("/api/v1/admin/roles", headers=actors["employee"]["headers"])
    assert emp_resp.status_code == 403

    # HR admin cannot manage RBAC roles
    hr_resp = await client.get("/api/v1/admin/roles", headers=actors["hr_admin"]["headers"])
    assert hr_resp.status_code == 403

    # Super admin lists roles & permissions
    roles_resp = await client.get("/api/v1/admin/roles", headers=actors["super_admin"]["headers"])
    assert roles_resp.status_code == 200
    role_names = {r["name"] for r in roles_resp.json()}
    assert {"super_admin", "hr_admin", "manager", "employee"}.issubset(role_names)

    # Create a custom role
    create_resp = await client.post(
        "/api/v1/admin/roles",
        headers=actors["super_admin"]["headers"],
        json={
            "name": "payroll_auditor",
            "description": "Read-only payroll auditor",
            "permission_codes": ["payroll:read", "reports:read"],
        },
    )
    assert create_resp.status_code == 201
    custom_role_id = create_resp.json()["id"]

    # Assign custom role to employee user
    assign_resp = await client.put(
        f"/api/v1/admin/users/{actors['employee']['user_id']}/roles",
        headers=actors["super_admin"]["headers"],
        json={"role_names": ["employee", "payroll_auditor"]},
    )
    assert assign_resp.status_code == 200
    assert "payroll_auditor" in assign_resp.json()["roles"]

    # Delete custom role succeeds, deleting system role fails
    del_resp = await client.delete(
        f"/api/v1/admin/roles/{custom_role_id}",
        headers=actors["super_admin"]["headers"],
    )
    assert del_resp.status_code == 200

    system_role = next(r for r in roles_resp.json() if r["name"] == "employee")
    del_sys = await client.delete(
        f"/api/v1/admin/roles/{system_role['id']}",
        headers=actors["super_admin"]["headers"],
    )
    assert del_sys.status_code == 422


async def test_unauthenticated_access_rejected(client: AsyncClient, test_env):
    resp = await client.get("/api/v1/employees")
    assert resp.status_code == 401
