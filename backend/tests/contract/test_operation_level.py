"""操作授权级别契约（edit_delete / edit / view）与管理员删除权限。"""

import pytest

from app.models import OP_EDIT, OP_VIEW, KeyProjectGrant, Ticket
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

VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _create_ticket(client, project, title="测试工单"):
    resp = await client.post(
        f"/api/projects/{project.id}/tickets",
        json={"title": title, "cvss_vector": VECTOR, "meta": META_OK, "target": "http://t.example.com"},
    )
    return resp


async def test_admin_can_delete_any_ticket(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)

    _auth(client, key_session(db, key))
    ticket = (await _create_ticket(client, project)).json()

    _auth(client, admin_session(db, admin))
    resp = await client.delete(f"/api/tickets/{ticket['id']}")
    assert resp.status_code == 204
    assert db.get(Ticket, ticket["id"]) is None


async def test_key_delete_requires_edit_delete_level(client, db):
    """edit 级别可提单可编辑但不可删除；view 级别只读。"""
    admin = create_admin(db)
    project = create_project(db)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)

    _auth(client, key_session(db, key))
    ticket = (await _create_ticket(client, project)).json()

    # 降为 edit：可编辑、不可删除
    grant_row = (
        db.query(KeyProjectGrant)
        .filter_by(key_id=key.id, project_id=project.id)
        .first()
    )
    grant_row.operation_level = OP_EDIT
    db.commit()

    resp = await client.patch(
        f"/api/tickets/{ticket['id']}",
        json={"title": "改过标题", "cvss_vector": VECTOR, "meta": META_OK},
    )
    assert resp.status_code == 200
    resp = await client.delete(f"/api/tickets/{ticket['id']}")
    assert resp.status_code == 403
    assert "不包含删除" in resp.json()["detail"]

    # 降为 view：不能提交、不能编辑、能看列表
    grant_row.operation_level = OP_VIEW
    db.commit()
    resp = await _create_ticket(client, project, "再来一张")
    assert resp.status_code == 403
    assert "仅浏览" in resp.json()["detail"]
    resp = await client.patch(
        f"/api/tickets/{ticket['id']}",
        json={"title": "再改", "cvss_vector": VECTOR, "meta": META_OK},
    )
    assert resp.status_code == 403
    resp = await client.get(f"/api/projects/{project.id}/tickets")
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    # 升回 edit_delete：可删除
    grant_row.operation_level = "edit_delete"
    db.commit()
    resp = await client.delete(f"/api/tickets/{ticket['id']}")
    assert resp.status_code == 204


async def test_me_exposes_operation_level(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)
    grant_row = (
        db.query(KeyProjectGrant).filter_by(key_id=key.id, project_id=project.id).first()
    )
    grant_row.operation_level = OP_VIEW
    db.commit()

    _auth(client, key_session(db, key))
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 200
    projects = resp.json()["projects"]
    assert projects[0]["operation_level"] == "view"


async def test_issue_with_grant_levels_and_set_level(client, db):
    admin = create_admin(db)
    p1 = create_project(db, name="P1")
    p2 = create_project(db, name="P2")

    _auth(client, admin_session(db, admin))
    resp = await client.post(
        f"/api/admin/projects/{p1.id}/keys",
        json={
            "display_name": "观察员",
            "expires_days": 7,
            "grants": [
                {"project_id": str(p1.id), "operation_level": "view"},
                {"project_id": str(p2.id), "operation_level": "edit"},
            ],
        },
    )
    assert resp.status_code == 201, resp.text

    # key 汇总应带 project_grants 级别
    keys = (await client.get("/api/admin/keys")).json()
    target = next(k for k in keys if k["display_name"] == "观察员")
    levels = {str(g["project_id"]): g["operation_level"] for g in target["project_grants"]}
    assert levels[str(p1.id)] == "view"
    assert levels[str(p2.id)] == "edit"

    # set_level 调整
    resp = await client.post(
        f"/api/admin/keys/{target['id']}/grants",
        json={"project_id": str(p1.id), "action": "set_level", "operation_level": "edit"},
    )
    assert resp.status_code == 200
    keys = (await client.get("/api/admin/keys")).json()
    target = next(k for k in keys if k["display_name"] == "观察员")
    levels = {str(g["project_id"]): g["operation_level"] for g in target["project_grants"]}
    assert levels[str(p1.id)] == "edit"

    # 非法级别被拒
    resp = await client.post(
        f"/api/admin/keys/{target['id']}/grants",
        json={"project_id": str(p1.id), "action": "set_level", "operation_level": "sudo"},
    )
    assert resp.status_code == 422
