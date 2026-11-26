"""Authentication workflow tests: register, login, refresh rotation, logout, and reset."""

from httpx import AsyncClient


async def test_register_login_me_and_duplicate_conflict(client: AsyncClient, test_env):
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@eems.example.com",
            "password": "StrongPassword!1",
            "full_name": "New User",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["email"] == "newuser@eems.example.com"
    assert "employee" in data["roles"]

    dup = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@eems.example.com",
            "password": "StrongPassword!1",
            "full_name": "Duplicate",
        },
    )
    assert dup.status_code == 409

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "newuser@eems.example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "newuser@eems.example.com", "password": "StrongPassword!1"},
    )
    assert login.status_code == 200
    tokens = login.json()
    assert tokens["access_token"]
    assert tokens["refresh_token"]

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "newuser@eems.example.com"


async def test_refresh_token_rotation_and_reuse_revokes_family(client: AsyncClient, test_env):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "rotator@eems.example.com",
            "password": "StrongPassword!1",
            "full_name": "Token Rotator",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "rotator@eems.example.com", "password": "StrongPassword!1"},
    )
    refresh_1 = login.json()["refresh_token"]

    rotated = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rotated.status_code == 200
    refresh_2 = rotated.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Reusing refresh_1 must fail AND revoke the entire token family (including refresh_2)
    reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse.status_code == 401

    after_reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert after_reuse.status_code == 401


async def test_logout_and_password_reset_flow(client: AsyncClient, test_env):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "resetuser@eems.example.com",
            "password": "OldPassword!1",
            "full_name": "Reset User",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "resetuser@eems.example.com", "password": "OldPassword!1"},
    )
    access_token = login.json()["access_token"]
    refresh_token = login.json()["refresh_token"]

    logout_resp = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh_token},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert logout_resp.status_code == 200

    post_logout_refresh = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
    )
    assert post_logout_refresh.status_code == 401

    reset_req = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "resetuser@eems.example.com"},
    )
    assert reset_req.status_code == 200
    reset_token = reset_req.json()["reset_token"]
    assert reset_token

    confirm = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "NewPassword!99"},
    )
    assert confirm.status_code == 200

    # Reusing single-use reset token fails
    confirm_again = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "AnotherPassword!1"},
    )
    assert confirm_again.status_code == 401

    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "resetuser@eems.example.com", "password": "NewPassword!99"},
    )
    assert new_login.status_code == 200
