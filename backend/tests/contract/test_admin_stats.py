"""管理端汇总看板契约（GET /api/admin/stats）——全局/项目维度、时间筛选、趋势。"""

from datetime import timedelta

import pytest

from app.models import Ticket, utcnow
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

TARGET = "http://10.0.0.8/admin"


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _create_ticket(client, project, title, vector):
    resp = await client.post(
        f"/api/projects/{project.id}/tickets",
        json={"title": title, "cvss_vector": vector, "meta": META_OK, "target": TARGET},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_global_stats_and_project_dimension(client, db):
    admin = create_admin(db)
    proj_a = create_project(db, name="项目A")
    proj_b = create_project(db, name="项目B")
    key, _ = create_key(db, admin, display_name="张三")
    grant(db, key, proj_a, admin)
    grant(db, key, proj_b, admin)

    _auth(client, key_session(db, key))
    created = [
        await _create_ticket(client, proj_a, "SQL 注入", "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H"),
        await _create_ticket(client, proj_a, "存储型 XSS", "CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:C/C:H/I:L/A:N"),
        await _create_ticket(client, proj_b, "弱口令", "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:L/I:L/A:L"),
    ]
    _auth(client, admin_session(db, admin))

    resp = await client.get("/api/admin/stats")
    assert resp.status_code == 200
    body = resp.json()

    assert body["scope"] == "global"
    # 项目维度
    assert body["overview"]["projects_total"] == 2
    assert body["overview"]["projects_active"] == 2
    assert body["overview"]["tickets_total"] == 3
    assert body["overview"]["tickets_in_range"] == 3
    assert body["overview"]["today_count"] == 3
    assert body["overview"]["active_keys"] == 1
    assert body["overview"]["testers_total"] == 1
    assert body["overview"]["max_score"] == max(t["cvss_score"] for t in created)
    # 严重度分布与提交结果一致
    expect = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for t in created:
        expect[t["severity"]] += 1
    assert {k: body["severity"][k] for k in expect} == expect
    assert body["severity"]["total"] == 3
    # 项目列表维度
    by_name = {p["name"]: p for p in body["projects"]}
    assert by_name["项目A"]["ticket_count"] == 2
    assert by_name["项目B"]["ticket_count"] == 1
    assert by_name["项目A"]["today_count"] == 2
    assert by_name["项目A"]["last_ticket_at"] is not None
    # 趋势固定 14 天，今日桶包含全部
    assert len(body["trend"]) == 14
    assert body["trend"][-1]["count"] == 3
    # Top 目标
    assert body["top_targets"][0]["target"] == TARGET
    assert body["top_targets"][0]["count"] == 3
    # 最近工单带项目名与提交人
    assert len(body["recent_tickets"]) == 3
    assert {r["project_name"] for r in body["recent_tickets"]} == {"项目A", "项目B"}
    assert {r["submitter"] for r in body["recent_tickets"]} == {"张三"}
    assert all(r["seq_label"].startswith("#") for r in body["recent_tickets"])


async def test_project_scope_and_days_filter(client, db):
    admin = create_admin(db)
    proj_a = create_project(db, name="项目A")
    proj_b = create_project(db, name="项目B")
    key, _ = create_key(db, admin)
    grant(db, key, proj_a, admin)
    grant(db, key, proj_b, admin)

    _auth(client, key_session(db, key))
    old_ticket = await _create_ticket(client, proj_a, "5 天前的老洞", "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")
    await _create_ticket(client, proj_a, "今天的新洞", "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")
    await _create_ticket(client, proj_b, "B 项目", "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:L/I:L/A:L")
    _auth(client, admin_session(db, admin))

    # 把第一条工单挪到 5 天前
    row = db.get(Ticket, old_ticket["id"])
    row.created_at = utcnow() - timedelta(days=5)
    db.commit()

    # 项目 A + 今天：只含今天的 1 条
    resp = await client.get(f"/api/admin/stats?project_id={proj_a.id}&days=1")
    body = resp.json()
    assert body["scope"] == "project"
    assert body["project_name"] == "项目A"
    assert body["overview"]["tickets_total"] == 2
    assert body["overview"]["tickets_in_range"] == 1
    assert body["severity"]["total"] == 1
    assert len(body["recent_tickets"]) == 1
    assert body["recent_tickets"][0]["title"] == "今天的新洞"

    # 项目 A + 全部：2 条
    resp = await client.get(f"/api/admin/stats?project_id={proj_a.id}&days=0")
    assert resp.json()["overview"]["tickets_in_range"] == 2

    # 全局 + 最近3天：排除 5 天前那条
    resp = await client.get("/api/admin/stats?days=3")
    body = resp.json()
    assert body["overview"]["tickets_in_range"] == 2
    assert body["overview"]["tickets_total"] == 3

    # 无权限：key 用户不可访问
    _auth(client, key_session(db, key))
    assert (await client.get("/api/admin/stats")).status_code == 403


async def test_deleted_project_tickets_excluded(client, db):
    """删除项目后，其工单不计入全局统计口径（工单数据保留但入口已删）。"""
    admin = create_admin(db)
    proj = create_project(db, name="将被删除的项目")
    key, _ = create_key(db, admin)
    grant(db, key, proj, admin)

    _auth(client, key_session(db, key))
    await _create_ticket(client, proj, "孤儿工单", "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")
    _auth(client, admin_session(db, admin))

    resp = await client.get("/api/admin/stats")
    assert resp.json()["overview"]["tickets_total"] == 1

    resp = await client.delete(
        f"/api/admin/projects/{proj.id}", headers={"X-Confirm": "DELETE"}
    )
    assert resp.status_code == 200

    body = (await client.get("/api/admin/stats")).json()
    assert body["overview"]["projects_total"] == 0
    assert body["overview"]["tickets_total"] == 0
    assert body["overview"]["tickets_in_range"] == 0
    assert body["severity"]["total"] == 0
    assert body["recent_tickets"] == []
    assert body["top_targets"] == []
