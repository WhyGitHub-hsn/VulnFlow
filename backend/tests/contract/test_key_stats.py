"""测试人员汇总看板契约（GET /api/stats）——严格本人数据、授权项目范围。"""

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


async def _create_ticket(client, project, title, target="http://t.example.com"):
    resp = await client.post(
        f"/api/projects/{project.id}/tickets",
        json={"title": title, "cvss_vector": VECTOR, "meta": META_OK, "target": target},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_key_stats_scoped_to_own_tickets_and_projects(client, db):
    admin = create_admin(db)
    proj_a = create_project(db, name="项目A")
    proj_b = create_project(db, name="项目B")
    proj_c = create_project(db, name="项目C")
    key_me, _ = create_key(db, admin, display_name="张三")
    key_other, _ = create_key(db, admin, display_name="李四")
    grant(db, key_me, proj_a, admin)
    grant(db, key_me, proj_b, admin)
    grant(db, key_other, proj_a, admin)
    grant(db, key_other, proj_c, admin)

    _auth(client, key_session(db, key_me))
    await _create_ticket(client, proj_a, "我的A1")
    await _create_ticket(client, proj_a, "我的A2", target="http://a2.example.com")
    _auth(client, key_session(db, key_other))
    await _create_ticket(client, proj_a, "别人的A")
    await _create_ticket(client, proj_c, "别人的C")

    _auth(client, key_session(db, key_me))
    resp = await client.get("/api/stats")
    assert resp.status_code == 200
    body = resp.json()
    # 只统计本人工单与授权项目（项目C 授权外不可见）
    assert body["scope"] == "mine"
    assert body["overview"]["tickets_total"] == 2
    assert body["severity"]["total"] == 2
    assert [p["name"] for p in body["projects"]] == ["项目A", "项目B"]
    assert body["overview"]["projects_total"] == 2
    # 最近工单只含本人
    assert {r["title"] for r in body["recent_tickets"]} == {"我的A1", "我的A2"}
    # Top 目标只来自本人工单
    assert all(t["count"] <= 2 for t in body["top_targets"])
    assert all("t.example.com" in t["target"] or "a2.example.com" in t["target"] for t in body["top_targets"])

    # 项目筛选：仅授权内
    resp = await client.get(f"/api/stats?project_id={proj_b.id}")
    assert resp.json()["overview"]["tickets_total"] == 0
    # 未授权项目 → 403
    resp = await client.get(f"/api/stats?project_id={proj_c.id}")
    assert resp.status_code == 403

    # 管理员视图不受影响：全局 4 张
    _auth(client, admin_session(db, admin))
    body = (await client.get("/api/admin/stats")).json()
    assert body["overview"]["tickets_total"] == 4


async def test_key_stats_requires_key_principal(client, db):
    create_admin(db)
    # 未登录
    assert (await client.get("/api/stats")).status_code == 401
