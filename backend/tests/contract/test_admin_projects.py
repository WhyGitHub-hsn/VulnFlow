"""T014：项目管理契约（FR-001/002/003 + 角色守卫）。"""

import pytest

from tests.factories import admin_session, create_admin, create_project, key_session

pytestmark = pytest.mark.asyncio


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _create_project(client, name="演练-A", remark=None):
    payload = {"name": name}
    if remark is not None:
        payload["remark"] = remark
    return await client.post("/api/admin/projects", json=payload)


async def test_create_project(client, db):
    _auth(client, admin_session(db, create_admin(db)))
    resp = await _create_project(client, name="演练-A", remark="内网渗透")
    assert resp.status_code in (200, 201)
    body = resp.json()
    assert body["name"] == "演练-A"
    assert body["status"] == "active"
    assert body["id"]


async def test_create_project_requires_name(client, db):
    _auth(client, admin_session(db, create_admin(db)))
    resp = await client.post("/api/admin/projects", json={})
    assert resp.status_code == 422


async def test_project_list(client, db):
    _auth(client, admin_session(db, create_admin(db)))
    await _create_project(client, name="P1")
    await _create_project(client, name="P2")
    resp = await client.get("/api/admin/projects")
    assert resp.status_code == 200
    names = [p["name"] for p in resp.json()]
    assert names == ["P1", "P2"]


async def test_archive_and_unarchive(client, db):
    _auth(client, admin_session(db, create_admin(db)))
    project_id = (await _create_project(client)).json()["id"]

    resp = await client.post(f"/api/admin/projects/{project_id}/archive", json={"archive": True})
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"

    resp = await client.post(f"/api/admin/projects/{project_id}/archive", json={"archive": False})
    assert resp.status_code == 200
    assert resp.json()["status"] == "active"


async def test_delete_requires_confirm_header(client, db):
    _auth(client, admin_session(db, create_admin(db)))
    project = await _create_project(client, name="待删项目")
    project_id = project.json()["id"]

    resp = await client.delete(f"/api/admin/projects/{project_id}")
    assert resp.status_code == 428, "删除必须携带确认（FR-003 二次确认）"

    resp = await client.delete(
        f"/api/admin/projects/{project_id}", headers={"X-Confirm": "DELETE"}
    )
    assert resp.status_code in (200, 204)

    resp = await client.get("/api/admin/projects")
    assert "待删项目" not in [p["name"] for p in resp.json()]


async def test_admin_only_guard(client, db):
    admin = create_admin(db)
    project_id = (await _create_project(client)).json()  # 未登录也拿不到，先建一个

    # 未登录 → 401
    assert (await client.get("/api/admin/projects")).status_code == 401

    # key 会话 → 403
    from tests.factories import create_key

    key, _plain = create_key(db, admin)
    _auth(client, key_session(db, key))
    assert (await client.get("/api/admin/projects")).status_code == 403
