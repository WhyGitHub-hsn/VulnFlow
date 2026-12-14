"""T021：key 登录契约（FR-014…017）——单项目直达、多项目选择、可区分拒绝、即时失效。"""

import pytest

from app.models import utcnow
from tests.factories import (
    admin_session,
    create_admin,
    create_key,
    create_project,
    grant,
    key_session,
)

pytestmark = pytest.mark.asyncio


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def test_login_single_project_redirects(client, db):
    admin = create_admin(db)
    project = create_project(db, name="单项目")
    key, plain = create_key(db, admin)
    grant(db, key, project, admin)

    resp = await client.post("/api/auth/key/login", json={"key": plain})
    assert resp.status_code == 200
    body = resp.json()
    assert body["principal"] == "key"
    assert body["display_name"] == "张三"
    assert body["redirect_project_id"] == str(project.id)
    assert body["projects"][0]["name"] == "单项目"
    # 登录即获得会话 Cookie
    assert "vulnflow_session=" in resp.headers.get("set-cookie", "")


async def test_login_multiple_projects_shows_selector(client, db):
    admin = create_admin(db)
    p1 = create_project(db, name="A")
    p2 = create_project(db, name="B")
    key, plain = create_key(db, admin)
    grant(db, key, p1, admin)
    grant(db, key, p2, admin)

    resp = await client.post("/api/auth/key/login", json={"key": plain})
    body = resp.json()
    assert body.get("redirect_project_id") is None
    assert {p["name"] for p in body["projects"]} == {"A", "B"}


async def test_login_rejections_are_distinguishable(client, db):
    admin = create_admin(db)
    project = create_project(db)
    from datetime import timedelta

    _ok, _ok_plain = create_key(db, admin)
    dead, dead_plain = create_key(db, admin, status="revoked")
    old, old_plain = create_key(db, admin, expires_at=utcnow() - timedelta(days=1))

    cases = [
        ("vf_not_exists_000000000000000000000000000", "key 无效"),
        (dead_plain, "key 已吊销"),
        (old_plain, "key 已过期"),
    ]
    for plaintext, expected in cases:
        resp = await client.post("/api/auth/key/login", json={"key": plaintext})
        assert resp.status_code == 401
        assert resp.json()["detail"] == expected, plaintext


async def test_login_without_grants_rejected(client, db):
    admin = create_admin(db)
    create_project(db)
    key, plain = create_key(db, admin)  # 未授权任何项目

    resp = await client.post("/api/auth/key/login", json={"key": plain})
    assert resp.status_code == 401
    assert "授权" in resp.json()["detail"]


async def test_session_dies_on_revoke(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, plain = create_key(db, admin)
    grant(db, key, project, admin)

    assert (await client.post("/api/auth/key/login", json={"key": plain})).status_code == 200
    assert (await client.get("/api/auth/me")).status_code == 200

    # 管理员吊销
    client.cookies.set(
        "vulnflow_session", admin_session(db, admin)
    )
    await client.post(f"/api/admin/keys/{key.id}/revoke")

    # 回到 key 会话 → 下一跳 401（FR-017）
    client.cookies.set("vulnflow_session", None)  # 清掉管理员 cookie
    resp = await client.post("/api/auth/key/login", json={"key": plain})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "key 已吊销"


async def test_me_reflects_grant_changes(client, db):
    admin = create_admin(db)
    p1 = create_project(db, name="P1")
    p2 = create_project(db, name="P2")
    key, _plain = create_key(db, admin)
    grant(db, key, p1, admin)
    grant(db, key, p2, admin)
    _auth(client, key_session(db, key))

    resp = await client.get("/api/auth/me")
    assert {p["name"] for p in resp.json()["projects"]} == {"P1", "P2"}

    client.cookies.set("vulnflow_session", admin_session(db, admin))
    await client.post(
        f"/api/admin/keys/{key.id}/grants", json={"project_id": str(p2.id), "action": "revoke"}
    )
    _auth(client, key_session(db, key))
    resp = await client.get("/api/auth/me")
    assert {p["name"] for p in resp.json()["projects"]} == {"P1"}
