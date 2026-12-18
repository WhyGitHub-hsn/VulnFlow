"""T015（002 US2）：个人模板契约——创建/列表隔离/校验/重名/项目闸门。"""

import pytest

from tests.factories import (
    META_OK,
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


async def _setup(db, *, extra_key=False):
    admin = create_admin(db)
    project = create_project(db)
    key, _plain = create_key(db, admin, display_name="张三")
    grant(db, key, project, admin)
    other_key = None
    if extra_key:
        other_key, _p2 = create_key(db, admin, display_name="李四")
        grant(db, other_key, project, admin)
    return admin, project, key, other_key


def _body(**overrides):
    body = {"name": "iEMS 标准模板", "shared": False, "meta": dict(META_OK)}
    body.update(overrides)
    return body


async def test_key_creates_personal_template(client, db):
    _admin, project, key, _other = await _setup(db)
    _auth(client, key_session(db, key))

    resp = await client.post(f"/api/projects/{project.id}/templates", json=_body())
    assert resp.status_code == 201, resp.text
    out = resp.json()
    assert out["scope"] == "personal"
    assert out["shared"] is False
    assert out["is_mine"] is True and out["can_edit"] is True and out["can_delete"] is True
    assert out["created_by"] == {"type": "key", "id": str(key.id), "display_name": "张三"}
    assert out["meta"] == META_OK
    # 原样保留
    resp2 = await client.post(
        f"/api/projects/{project.id}/templates",
        json=_body(meta=dict(META_OK, product="  ZXEDM iEMS  ")),
    )
    assert resp2.json()["meta"]["product"] == "  ZXEDM iEMS  "


async def test_list_contains_only_own_templates(client, db):
    admin, project, key, other_key = await _setup(db, extra_key=True)
    _auth(client, key_session(db, key))
    (await client.post(f"/api/projects/{project.id}/templates", json=_body())).raise_for_status()

    # 另一测试人员的列表不含张三的模板（未共享 = 完全不可见，FR-012）
    _auth(client, key_session(db, other_key))
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []

    # 管理员也不可见他人未共享私有模板（data-model 权限矩阵）
    _auth(client, admin_session(db, admin))
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []

    # 张三自己可见
    _auth(client, key_session(db, key))
    mine = (await client.get(f"/api/projects/{project.id}/templates")).json()
    assert len(mine) == 1 and mine[0]["is_mine"] is True


async def test_create_validation_errors(client, db):
    _admin, project, key, _other = await _setup(db)
    _auth(client, key_session(db, key))

    resp = await client.post(f"/api/projects/{project.id}/templates", json=_body(name="   "))
    assert resp.status_code == 400
    assert "名称" in resp.json()["detail"]

    resp = await client.post(
        f"/api/projects/{project.id}/templates",
        json=_body(meta=dict(META_OK, type="audit")),
    )
    assert resp.status_code == 400
    assert "type" in resp.json()["detail"]

    resp = await client.post(
        f"/api/projects/{project.id}/templates",
        json=_body(meta=dict(META_OK, product=None)),
    )
    assert resp.status_code == 400
    assert "product" in resp.json()["detail"]


async def test_duplicate_names_allowed(client, db):
    _admin, project, key, _other = await _setup(db)
    _auth(client, key_session(db, key))

    first = await client.post(f"/api/projects/{project.id}/templates", json=_body())
    second = await client.post(f"/api/projects/{project.id}/templates", json=_body())
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    names = (await client.get(f"/api/projects/{project.id}/templates")).json()
    assert len(names) == 2 and all(t["name"] == "iEMS 标准模板" for t in names)


async def test_project_gates(client, db):
    admin, project, key, _other = await _setup(db)
    _auth(client, key_session(db, key))

    # 项目不存在 → 403（key 视角不泄露存在性，沿工单口径；admin 视角才 404，见 US3）
    import uuid as _uuid

    resp = await client.post(f"/api/projects/{_uuid.uuid4()}/templates", json=_body())
    assert resp.status_code == 403

    # 未授权项目 → 403
    other_project = create_project(db, name="未授权项目")
    resp = await client.post(f"/api/projects/{other_project.id}/templates", json=_body())
    assert resp.status_code == 403
    resp = await client.get(f"/api/projects/{other_project.id}/templates")
    assert resp.status_code == 403

    # 归档项目 → 403（key 视角按不可进入闸门）
    from app.models import PROJECT_ARCHIVED

    archived = create_project(db, name="已归档", status=PROJECT_ARCHIVED)
    grant(db, key, archived, admin)
    resp = await client.get(f"/api/projects/{archived.id}/templates")
    assert resp.status_code == 403
