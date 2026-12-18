"""T019（002 US3）：管理员项目级模板契约——下发全员可见/测试人员只读/管理员删除权。

快照断言：模板任何变化不影响已提交工单 meta（FR-006）。
"""

import uuid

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

FULL_VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"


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


def _tpl_body(**overrides):
    body = {"name": "项目标准模板", "meta": dict(META_OK)}
    body.update(overrides)
    return body


async def _create_ticket(client, project_id) -> str:
    resp = await client.post(
        f"/api/projects/{project_id}/tickets",
        json={"title": "快照工单", "cvss_vector": FULL_VECTOR, "meta": dict(META_OK)},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def test_admin_creates_project_template(client, db):
    admin, project, key, other_key = await _setup(db, extra_key=True)
    _auth(client, admin_session(db, admin))

    resp = await client.post(
        f"/api/projects/{project.id}/templates", json=_tpl_body(shared=True)
    )
    assert resp.status_code == 201, resp.text
    out = resp.json()
    # shared 恒 false（项目级天然全员可见，无此开关）
    assert out["scope"] == "project" and out["shared"] is False
    assert out["created_by"]["type"] == "admin"
    assert out["is_mine"] is True and out["can_delete"] is True

    # 该项目两个测试人员均可见可用，但只读（无编辑/删除权）
    for k in (key, other_key):
        _auth(client, key_session(db, k))
        rows = (await client.get(f"/api/projects/{project.id}/templates")).json()
        assert len(rows) == 1
        assert rows[0]["is_mine"] is False
        assert rows[0]["can_edit"] is False and rows[0]["can_delete"] is False


async def test_key_cannot_manage_project_template(client, db):
    admin, project, key, _other = await _setup(db)
    _auth(client, admin_session(db, admin))
    tpl = (
        await client.post(f"/api/projects/{project.id}/templates", json=_tpl_body())
    ).json()

    _auth(client, key_session(db, key))
    resp = await client.patch(
        f"/api/templates/{tpl['id']}", json={"name": "篡改"}
    )
    assert resp.status_code == 404
    resp = await client.delete(f"/api/templates/{tpl['id']}")
    assert resp.status_code == 404


async def test_admin_delete_any_and_snapshot_intact(client, db):
    admin, project, key, _other = await _setup(db)
    _auth(client, key_session(db, key))
    ticket_id = await _create_ticket(client, project.id)

    _auth(client, admin_session(db, admin))
    # 管理员可删测试人员已共享模板（治理权；未共享私有本就不可见）
    _auth(client, key_session(db, key))
    (await client.post(
        f"/api/projects/{project.id}/templates",
        json=_tpl_body(name="张三的", shared=True),
    )).raise_for_status()
    _auth(client, admin_session(db, admin))
    rows = (await client.get(f"/api/projects/{project.id}/templates")).json()
    assert len(rows) == 1 and rows[0]["can_delete"] is True

    resp = await client.delete(f"/api/templates/{rows[0]['id']}")
    assert resp.status_code == 204

    # 快照不变性：删除模板后已提交工单 meta 逐字符不变（FR-006）
    _auth(client, key_session(db, key))
    got = (await client.get(f"/api/tickets/{ticket_id}")).json()["meta"]
    assert got == META_OK


async def test_admin_visibility_matrix(client, db):
    admin, project, key, _other = await _setup(db)
    _auth(client, key_session(db, key))
    # 张三：一个共享、一个私有
    (await client.post(
        f"/api/projects/{project.id}/templates", json=_tpl_body(name="共享的", shared=True)
    )).raise_for_status()
    (await client.post(
        f"/api/projects/{project.id}/templates", json=_tpl_body(name="私有的")
    )).raise_for_status()

    _auth(client, admin_session(db, admin))
    names = [t["name"] for t in (await client.get(f"/api/projects/{project.id}/templates")).json()]
    assert "共享的" in names
    assert "私有的" not in names  # 他人未共享私有对管理员不可见

    # 管理员访问不存在项目 → 404
    resp = await client.get(f"/api/projects/{uuid.uuid4()}/templates")
    assert resp.status_code == 404
