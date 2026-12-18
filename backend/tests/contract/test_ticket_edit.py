"""T036：工单自助编辑/删除契约（FR-025/027/028）——仅限本人；编号不复用。"""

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

VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
MEDIUM_VECTOR = "CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:H/I:H/A:H"  # 7.5 high（官方 Badlock SAMBA）


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _make_ticket(client, db, display_name="张三"):
    admin = create_admin(db)
    project = create_project(db)
    key, _ = create_key(db, admin, display_name=display_name)
    other, _o = create_key(db, admin, display_name="李四")
    grant(db, key, project, admin)
    grant(db, other, project, admin)
    _auth(client, key_session(db, key))
    ticket = (
        await client.post(
            f"/api/projects/{project.id}/tickets",
            json={"title": "初始标题", "cvss_vector": VECTOR, "meta": META_OK},
        )
    ).json()
    return admin, project, key, other, ticket


async def test_owner_patch_recomputes(client, db):
    admin, project, key, other, ticket = await _make_ticket(client, db)
    _auth(client, key_session(db, key))
    resp = await client.patch(
        f"/api/tickets/{ticket['id']}",
        json={"title": "改后的标题", "cvss_vector": MEDIUM_VECTOR, "meta": META_OK},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "改后的标题"
    assert abs(body["cvss_score"] - 7.5) < 1e-9, "vector 变更后必须服务端重算"
    assert body["severity"] == "high"


async def test_owner_delete_and_seq_not_reused(client, db):
    admin, project, key, other, ticket = await _make_ticket(client, db)
    _auth(client, key_session(db, key))
    resp = await client.delete(f"/api/tickets/{ticket['id']}")
    assert resp.status_code in (200, 204)
    assert (await client.get(f"/api/tickets/{ticket['id']}")).status_code == 404

    # 新工单编号继续递增（FR-025 不复用）
    _auth(client, key_session(db, key))
    new = (
        await client.post(
            f"/api/projects/{project.id}/tickets",
            json={"title": "新工单", "cvss_vector": VECTOR, "meta": META_OK},
        )
    ).json()
    assert new["seq"] == ticket["seq"] + 1


async def test_other_key_cannot_edit_or_delete(client, db):
    admin, project, key, other, ticket = await _make_ticket(client, db)
    _auth(client, key_session(db, other))
    assert (
        await client.patch(
            f"/api/tickets/{ticket['id']}", json={"title": "篡改", "cvss_vector": VECTOR, "meta": META_OK}
        )
    ).status_code == 404
    assert (await client.delete(f"/api/tickets/{ticket['id']}")).status_code == 404


async def test_admin_cannot_edit_but_can_delete_tester_ticket(client, db):
    """编辑仅限提交人（管理员无编辑权）；删除管理员与提交人均可（新权限模型）。"""
    admin, project, key, other, ticket = await _make_ticket(client, db)
    _auth(client, admin_session(db, admin))
    resp = await client.patch(
        f"/api/tickets/{ticket['id']}", json={"title": "管理员改", "cvss_vector": VECTOR, "meta": META_OK}
    )
    assert resp.status_code == 403
    assert (await client.delete(f"/api/tickets/{ticket['id']}")).status_code == 204
