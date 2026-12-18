"""key 记录删除契约（DELETE /api/admin/keys/{id}）——软删、仅死条目可删。"""

from datetime import timedelta

import pytest

from app.models import ApiKey, Ticket, utcnow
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


async def test_delete_revoked_key_record(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, plaintext = create_key(db, admin)
    grant(db, key, project, admin)

    # key 提交一张工单（历史引用）
    _auth(client, key_session(db, key))
    ticket = (
        await client.post(
            f"/api/projects/{project.id}/tickets",
            json={"title": "历史工单", "cvss_vector": VECTOR, "meta": META_OK},
        )
    ).json()

    # active 不可删
    _auth(client, admin_session(db, admin))
    resp = await client.delete(f"/api/admin/keys/{key.id}")
    assert resp.status_code == 400

    # 吊销后可删
    await client.post(f"/api/admin/keys/{key.id}/revoke")
    resp = await client.delete(f"/api/admin/keys/{key.id}")
    assert resp.status_code == 200

    # 列表不再显示；重复删除 404；回查/吊销/调整授权 404
    keys = (await client.get("/api/admin/keys")).json()
    assert all(k["id"] != str(key.id) for k in keys)
    assert (await client.delete(f"/api/admin/keys/{key.id}")).status_code == 404
    assert (await client.get(f"/api/admin/keys/{key.id}/reveal")).status_code == 404
    assert (await client.post(f"/api/admin/keys/{key.id}/revoke")).status_code == 404

    # 历史工单仍在，提交人显示保留（软删行未物理删除）
    db.expire_all()  # API 在独立会话写入，刷新本地缓存
    row = db.get(Ticket, ticket["id"])
    assert row is not None
    submitter = db.get(ApiKey, row.created_by_key_id)
    assert submitter is not None and submitter.deleted_at is not None
    resp = await client.get(f"/api/admin/projects/{project.id}/tickets")
    assert resp.json()[0]["created_by"]["display_name"] == submitter.display_name

    # 已删除 key 的会话不可再访问（吊销已即时失效；此处再验证工单列表 401 由前端跳登录处理）


async def test_delete_expired_key_record(client, db):
    """已过期（派生态）也可删除记录。"""
    admin = create_admin(db)
    key, _ = create_key(db, admin, expires_at=utcnow() - timedelta(days=1))

    _auth(client, admin_session(db, admin))
    resp = await client.delete(f"/api/admin/keys/{key.id}")
    assert resp.status_code == 200
    keys = (await client.get("/api/admin/keys")).json()
    assert all(k["id"] != str(key.id) for k in keys)


async def test_delete_key_requires_admin(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)
    await client.post(f"/api/admin/keys/{key.id}/revoke")

    _auth(client, key_session(db, key))
    assert (await client.delete(f"/api/admin/keys/{key.id}")).status_code == 403
