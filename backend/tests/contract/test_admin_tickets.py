"""T033：管理员工单汇总契约（FR-029/030）——全可见、含姓名、不去重、归档只读。"""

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


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def test_admin_sees_all_tickets_with_submitter(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key_a, _ = create_key(db, admin, display_name="张三")
    key_b, _ = create_key(db, admin, display_name="李四")
    grant(db, key_a, project, admin)
    grant(db, key_b, project, admin)

    _auth(client, key_session(db, key_a))
    t1 = (
        await client.post(
            f"/api/projects/{project.id}/tickets",
            json={"title": "SQL 注入", "cvss_vector": VECTOR, "meta": META_OK},
        )
    ).json()
    _auth(client, key_session(db, key_b))
    t2 = (
        await client.post(
            f"/api/projects/{project.id}/tickets",
            json={"title": "弱口令", "cvss_vector": VECTOR, "meta": META_OK},
        )
    ).json()

    _auth(client, admin_session(db, admin))
    resp = await client.get(f"/api/admin/projects/{project.id}/tickets")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 2
    names = {t["created_by"]["display_name"] for t in body}
    assert names == {"张三", "李四"}
    assert {t["seq_label"] for t in body} == {t1["seq_label"], t2["seq_label"]}


async def test_duplicate_vulns_not_merged(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key_a, _ = create_key(db, admin)
    grant(db, key_a, project, admin)
    _auth(client, key_session(db, key_a))
    await client.post(
        f"/api/projects/{project.id}/tickets",
        json={"title": "相同漏洞", "cvss_vector": VECTOR, "meta": META_OK},
    )
    await client.post(
        f"/api/projects/{project.id}/tickets",
        json={"title": "相同漏洞", "cvss_vector": VECTOR, "meta": META_OK},
    )
    _auth(client, admin_session(db, admin))
    body = await client.get(f"/api/admin/projects/{project.id}/tickets")
    assert len(body.json()) == 2, "FR-030：重复漏洞不去重"


async def test_archived_readable_readonly_for_admin(client, db):
    from app.models import PROJECT_ARCHIVED

    admin = create_admin(db)
    project = create_project(db, status=PROJECT_ARCHIVED)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)
    _auth(client, admin_session(db, admin))
    resp = await client.get(f"/api/admin/projects/{project.id}/tickets")
    assert resp.status_code == 200


async def test_key_session_forbidden_on_admin_tickets(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)
    _auth(client, key_session(db, key))
    resp = await client.get(f"/api/admin/projects/{project.id}/tickets")
    assert resp.status_code == 403
