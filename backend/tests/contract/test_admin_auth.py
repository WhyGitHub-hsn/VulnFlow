"""T013：管理员认证契约（FR-018/019 起效前提）。

对应 contracts/api.md §1。
"""

import pytest

from tests.factories import create_admin

pytestmark = pytest.mark.asyncio


async def test_admin_login_success_sets_cookie(client, db):
    create_admin(db, username="boss", password="right-pw")
    resp = await client.post(
        "/api/auth/admin/login", json={"username": "boss", "password": "right-pw"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["principal"] == "admin"
    cookie = resp.cookies.get("vulnflow_session") or client.cookies.get("vulnflow_session")
    assert cookie, "登录必须 Set-Cookie（HttpOnly 会话）"
    assert "vulnflow_session=" in resp.headers.get("set-cookie", "")
    assert "httponly" in resp.headers.get("set-cookie", "").lower()


async def test_admin_login_wrong_password(client, db):
    create_admin(db, username="boss", password="right-pw")
    resp = await client.post(
        "/api/auth/admin/login", json={"username": "boss", "password": "nope"}
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "用户名或密码错误"


async def test_admin_login_unknown_user(client, db):
    resp = await client.post(
        "/api/auth/admin/login", json={"username": "ghost", "password": "x"}
    )
    assert resp.status_code == 401


async def test_me_with_session(client, db):
    admin = create_admin(db)
    client.cookies.set("vulnflow_session", "invalid-token")
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401

    from tests.factories import admin_session

    client.cookies.set("vulnflow_session", admin_session(db, admin))
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.json()["principal"] == "admin"


async def test_logout_invalidates_session(client, db):
    from tests.factories import admin_session

    admin = create_admin(db)
    token = admin_session(db, admin)
    client.cookies.set("vulnflow_session", token)
    assert (await client.get("/api/auth/me")).status_code == 200

    resp = await client.post("/api/auth/logout")
    assert resp.status_code == 204 or resp.status_code == 200

    client.cookies.set("vulnflow_session", token)
    assert (await client.get("/api/auth/me")).status_code == 401
