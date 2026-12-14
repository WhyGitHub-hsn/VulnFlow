"""T015：临时 key 契约（FR-004…013）——明文一次性、授权、吊销、汇总过滤。

两条硬验收线之一（key 明文只出现一次）在本文件锁定。
"""

import pytest

from app.core.security import sha256_hex
from app.models import ApiKey
from tests.factories import admin_session, create_admin, create_key, create_project, grant

pytestmark = pytest.mark.asyncio


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _issue(client, project_id, **overrides):
    payload = {"display_name": "张三", **overrides}
    return await client.post(f"/api/admin/projects/{project_id}/keys", json=payload)


async def test_issue_key_returns_plaintext_once(client, db):
    _auth(client, admin_session(db, create_admin(db)))
    project_id = (
        (await client.post("/api/admin/projects", json={"name": "P"})).json()["id"]
    )

    resp = await _issue(client, project_id, display_name="张三")
    assert resp.status_code == 201
    body = resp.json()
    assert body["plaintext_key"].startswith("vf_") and len(body["plaintext_key"]) == 35
    assert body["plaintext_key"] in body["login_url"], "登录链接必须内含 key"
    assert body["display_name"] == "张三"
    assert project_id in body["granted_project_ids"]

    # 库中只存 SHA-256 摘要，明文绝无踪迹
    stored = db.query(ApiKey).filter_by(display_name="张三").one()
    assert stored.key_hash == sha256_hex(body["plaintext_key"])

    # 任何接口不得再吐明文
    resp = await client.get(f"/api/admin/projects/{project_id}/keys")
    assert body["plaintext_key"] not in resp.text
    resp = await client.get("/api/admin/keys")
    assert body["plaintext_key"] not in resp.text


async def test_issue_key_default_and_custom_expiry(client, db):
    from datetime import datetime

    _auth(client, admin_session(db, create_admin(db)))
    project_id = (
        (await client.post("/api/admin/projects", json={"name": "P"})).json()["id"]
    )

    body7 = (await _issue(client, project_id)).json()
    days = (
        datetime.fromisoformat(body7["expires_at"])
        - datetime.fromisoformat(body7["created_at"])
    ).total_seconds() / 86400
    assert 6.9 <= days <= 7.1, "默认有效期 7 天（FR-007）"

    body3 = (await _issue(client, project_id, expires_days=3)).json()
    days3 = (
        datetime.fromisoformat(body3["expires_at"])
        - datetime.fromisoformat(body3["created_at"])
    ).total_seconds() / 86400
    assert 2.9 <= days3 <= 3.1, "自定义有效期生效"


async def test_issue_key_can_grant_other_projects(client, db):
    _auth(client, admin_session(db, create_admin(db)))
    p1 = (await client.post("/api/admin/projects", json={"name": "P1"})).json()["id"]
    p2 = (await client.post("/api/admin/projects", json={"name": "P2"})).json()["id"]

    body = (await _issue(client, p1, extra_project_ids=[p2])).json()
    assert sorted(body["granted_project_ids"]) == sorted([p1, p2])

    # 两个项目的 key 列表都能看到该 key
    for pid in (p1, p2):
        resp = await client.get(f"/api/admin/projects/{pid}/keys")
        assert "张三" in [k["display_name"] for k in resp.json()]


async def test_grant_and_revoke_single_project(client, db):
    _auth(client, admin_session(db, create_admin(db)))
    p1 = (await client.post("/api/admin/projects", json={"name": "P1"})).json()["id"]
    p2 = (await client.post("/api/admin/projects", json={"name": "P2"})).json()["id"]
    key_id = (await _issue(client, p1)).json()["key_id"]

    resp = await client.post(
        f"/api/admin/keys/{key_id}/grants", json={"project_id": p2, "action": "grant"}
    )
    assert resp.status_code == 200
    assert "张三" in [k["display_name"] for k in (await client.get(f"/api/admin/projects/{p2}/keys")).json()]

    # 移除 p1 授权：p1 消失，p2 不受影响（FR-010）
    resp = await client.post(
        f"/api/admin/keys/{key_id}/grants", json={"project_id": p1, "action": "revoke"}
    )
    assert resp.status_code == 200
    assert (await client.get(f"/api/admin/projects/{p1}/keys")).json() == []
    assert "张三" in [k["display_name"] for k in (await client.get(f"/api/admin/projects/{p2}/keys")).json()]


async def test_revoke_key_kills_sessions(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, _plain = create_key(db, admin)
    grant(db, key, project, admin)

    from tests.factories import key_session

    token = key_session(db, key)
    client.cookies.set("vulnflow_session", admin_session(db, admin))

    resp = await client.post(f"/api/admin/keys/{key.id}/revoke")
    assert resp.status_code == 200
    assert resp.json()["status"] == "revoked"

    # key 的既有会话下一跳即失效（FR-017）
    client.cookies.set("vulnflow_session", token)
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_keys_summary_filter(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key_ok, _ = create_key(db, admin, display_name="有效")
    key_dead, _ = create_key(db, admin, display_name="吊销", status="revoked")
    grant(db, key_ok, project, admin)

    client.cookies.set("vulnflow_session", admin_session(db, admin))

    resp = await client.get("/api/admin/keys")
    assert {k["display_name"] for k in resp.json()} == {"有效", "吊销"}

    resp = await client.get("/api/admin/keys", params={"status": "active"})
    assert {k["display_name"] for k in resp.json()} == {"有效"}

    resp = await client.get("/api/admin/keys", params={"status": "revoked"})
    assert {k["display_name"] for k in resp.json()} == {"吊销"}

    resp = await client.get("/api/admin/keys", params={"project_id": str(project.id)})
    assert {k["display_name"] for k in resp.json()} == {"有效"}


async def test_expired_key_shows_expired_status(client, db):
    """派生态：过期 key 在列表中标记 expired（FR-013）。"""
    from datetime import timedelta

    from app.models import utcnow

    admin = create_admin(db)
    create_key(db, admin, display_name="过期人", expires_at=utcnow() - timedelta(days=1))

    client.cookies.set("vulnflow_session", admin_session(db, admin))
    resp = await client.get("/api/admin/keys", params={"status": "expired"})
    assert {k["display_name"] for k in resp.json()} == {"过期人"}
