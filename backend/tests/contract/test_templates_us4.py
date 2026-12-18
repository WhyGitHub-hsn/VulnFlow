"""T022（002 US4）：共享与治理契约——共享生效/撤销、编辑边界、key 失效级联、快照终验。"""

from datetime import timedelta

import pytest

from app.models import utcnow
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


async def _setup(db):
    admin = create_admin(db)
    project = create_project(db)
    zhang, _p1 = create_key(db, admin, display_name="张三")
    li, _p2 = create_key(db, admin, display_name="李四")
    grant(db, zhang, project, admin)
    grant(db, li, project, admin)
    return admin, project, zhang, li


def _tpl_body(**overrides):
    body = {"name": "张三的模板", "meta": dict(META_OK)}
    body.update(overrides)
    return body


async def _create_ticket(client, project_id) -> str:
    resp = await client.post(
        f"/api/projects/{project_id}/tickets",
        json={"title": "快照工单", "cvss_vector": FULL_VECTOR, "meta": dict(META_OK)},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def test_share_lifecycle(client, db):
    admin, project, zhang, li = await _setup(db)
    _auth(client, key_session(db, zhang))
    tpl = (
        await client.post(f"/api/projects/{project.id}/templates", json=_tpl_body())
    ).json()

    # 李四起初看不到
    _auth(client, key_session(db, li))
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []

    # 张三打开共享（PATCH shared=true）→ 李四可见可用但只读
    _auth(client, key_session(db, zhang))
    resp = await client.patch(f"/api/templates/{tpl['id']}", json={"shared": True})
    assert resp.status_code == 200 and resp.json()["shared"] is True
    _auth(client, key_session(db, li))
    rows = (await client.get(f"/api/projects/{project.id}/templates")).json()
    assert len(rows) == 1 and rows[0]["can_edit"] is False and rows[0]["can_delete"] is False

    # 李四改他人共享模板 → 404；删他人共享模板 → 404
    assert (
        await client.patch(f"/api/templates/{tpl['id']}", json={"name": "篡改"})
    ).status_code == 404
    assert (await client.delete(f"/api/templates/{tpl['id']}")).status_code == 404

    # 取消共享 → 李四处消失；张三表单已填充值不受影响（纯前端行为，此处验证列表口径）
    _auth(client, key_session(db, zhang))
    assert (
        await client.patch(f"/api/templates/{tpl['id']}", json={"shared": False})
    ).status_code == 200
    _auth(client, key_session(db, li))
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []


async def test_owner_edits_own_template(client, db):
    _admin, project, zhang, _li = await _setup(db)
    _auth(client, key_session(db, zhang))
    tpl = (
        await client.post(
            f"/api/projects/{project.id}/templates",
            json=_tpl_body(meta=dict(META_OK, product="  ZXEDM iEMS  ")),
        )
    ).json()

    # 只改名称：meta 未传则不动，原样保留
    resp = await client.patch(f"/api/templates/{tpl['id']}", json={"name": "改名"})
    assert resp.status_code == 200, resp.text
    out = resp.json()
    assert out["name"] == "改名"
    assert out["meta"]["product"] == "  ZXEDM iEMS  "

    # 改 meta：传则整体校验并覆盖
    resp = await client.patch(
        f"/api/templates/{tpl['id']}",
        json={"meta": dict(META_OK, type="assessment")},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["meta"]["type"] == "assessment"

    # 非法 meta → 400
    assert (
        await client.patch(
            f"/api/templates/{tpl['id']}", json={"meta": dict(META_OK, product=None)}
        )
    ).status_code == 400


async def test_revoke_cascades_templates(client, db):
    admin, project, zhang, li = await _setup(db)
    _auth(client, key_session(db, zhang))
    ticket_id = await _create_ticket(client, project.id)
    # 张三：私有 + 共享各一
    (await client.post(
        f"/api/projects/{project.id}/templates", json=_tpl_body(name="私有模板")
    )).raise_for_status()
    (await client.post(
        f"/api/projects/{project.id}/templates", json=_tpl_body(name="共享模板", shared=True)
    )).raise_for_status()

    # 李四能看到共享模板
    _auth(client, key_session(db, li))
    assert len((await client.get(f"/api/projects/{project.id}/templates")).json()) == 1

    # 吊销张三 key → 其全部模板（含共享）物理消失
    _auth(client, admin_session(db, admin))
    resp = await client.post(f"/api/admin/keys/{zhang.id}/revoke")
    assert resp.status_code == 200

    _auth(client, key_session(db, li))
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []
    _auth(client, admin_session(db, admin))
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []

    # 物理删除断言：模板行已从库中清除（research D-7 事件级联）
    from sqlalchemy import select as _select

    from app.models import Template

    remaining = db.scalars(_select(Template)).all()
    assert remaining == []

    # 快照终验：吊销后张三历史工单 meta 逐字符不变
    _auth(client, admin_session(db, admin))
    got = (await client.get(f"/api/tickets/{ticket_id}")).json()["meta"]
    assert got == META_OK


async def test_delete_key_record_cascades_templates(client, db):
    admin, project, zhang, _li = await _setup(db)
    _auth(client, key_session(db, zhang))
    (await client.post(
        f"/api/projects/{project.id}/templates", json=_tpl_body(shared=True)
    )).raise_for_status()

    _auth(client, admin_session(db, admin))
    (await client.post(f"/api/admin/keys/{zhang.id}/revoke")).raise_for_status()
    (await client.delete(f"/api/admin/keys/{zhang.id}")).raise_for_status()
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []

    from sqlalchemy import select as _select

    from app.models import Template

    assert db.scalars(_select(Template)).all() == []


async def test_expired_key_templates_invisible(client, db):
    admin, project, zhang, li = await _setup(db)
    # 把张三 key 改为已过期
    zhang.expires_at = utcnow() - timedelta(days=1)
    db.commit()

    # 张三会话已失效（401），用李四与管理员视角验证过期属主模板不可见
    _auth(client, key_session(db, li))
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []
    _auth(client, admin_session(db, admin))
    assert (await client.get(f"/api/projects/{project.id}/templates")).json() == []
