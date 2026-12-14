"""T025：工单契约——编号、校验、服务端权威算分、payload 原样、隔离、并发编号。"""

import pytest

from tests.factories import create_admin, create_key, create_project, grant, key_session

pytestmark = pytest.mark.asyncio

FULL_VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"  # 9.8 critical


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _make_key_with_project(db):
    admin = create_admin(db)
    project = create_project(db)
    key, _plain = create_key(db, admin, display_name="张三")
    grant(db, key, project, admin)
    return admin, project, key


def _payload(**overrides):
    body = {
        "target": "http://10.0.0.8/admin",
        "title": "后台弱口令",
        "cvss_vector": FULL_VECTOR,
        "description": "描述",
        "location": "/admin/login",
        "payload": "admin\nadmin123\n<script>alert(1)</script>",
        "steps_html": "<p>1. 打开登录页</p><p>2. 输入 admin/admin123</p>",
    }
    body.update(overrides)
    return body


async def test_create_ticket_returns_seq_001(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    resp = await client.post(f"/api/projects/{project.id}/tickets", json=_payload())
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["seq"] == 1 and body["seq_label"] == "#001"
    assert abs(body["cvss_score"] - 9.8) < 1e-9
    assert body["severity"] == "critical"
    assert body["created_by"]["display_name"] == "张三"


async def test_second_ticket_seq_002_and_deleted_not_reused(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))
    first = (
        await client.post(f"/api/projects/{project.id}/tickets", json=_payload())
    ).json()
    second = (
        await client.post(f"/api/projects/{project.id}/tickets", json=_payload(title="第二张"))
    ).json()
    assert second["seq"] == 2

    # 删除第一张后，编号不回收（下一张仍为 #003）
    await client.delete(f"/api/tickets/{first['id']}")
    third = (
        await client.post(f"/api/projects/{project.id}/tickets", json=_payload(title="第三张"))
    ).json()
    assert third["seq"] == 3


async def test_required_fields_validated(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    resp = await client.post(f"/api/projects/{project.id}/tickets", json=_payload(title="   "))
    assert resp.status_code == 400
    assert "标题" in resp.json()["detail"]

    resp = await client.post(
        f"/api/projects/{project.id}/tickets", json=_payload(cvss_vector="CVSS:3.1/AV:N/AC:L")
    )
    assert resp.status_code == 400
    assert "向量" in resp.json()["detail"]


async def test_server_recomputes_and_ignores_client_score(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    body = _payload(cvss_score=1.0, severity="low")  # 客户端伪造低分
    resp = await client.post(f"/api/projects/{project.id}/tickets", json=body)
    assert resp.status_code == 201
    assert abs(resp.json()["cvss_score"] - 9.8) < 1e-9
    assert resp.json()["severity"] == "critical"


async def test_payload_preserved_verbatim(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))
    resp = await client.post(f"/api/projects/{project.id}/tickets", json=_payload())
    assert resp.json()["payload"] == "admin\nadmin123\n<script>alert(1)</script>"


async def test_isolation_other_key_ticket_is_404(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key_a, _ = create_key(db, admin, display_name="张三")
    key_b, _ = create_key(db, admin, display_name="李四")
    grant(db, key_a, project, admin)
    grant(db, key_b, project, admin)

    _auth(client, key_session(db, key_a))
    ticket = (
        await client.post(f"/api/projects/{project.id}/tickets", json=_payload())
    ).json()

    # 李四看张三的工单 → 404（与不存在同响应）
    _auth(client, key_session(db, key_b))
    resp = await client.get(f"/api/tickets/{ticket['id']}")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "工单不存在"
    resp = await client.get(f"/api/projects/{project.id}/tickets")
    assert resp.json() == []


async def test_concurrent_numbering_unique_and_contiguous(client, db):
    """20 并发提单：编号唯一、连续、无跳号（research D-09 硬验收线）。"""
    import concurrent.futures

    from app.db import SessionLocal
    from app.api.tickets import create_ticket
    from app.schemas.ticket import TicketIn

    admin = create_admin(db)
    project = create_project(db)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)
    key_id = key.id
    project_id = project.id

    payload = TicketIn(
        title=f"并发-{0}",
        cvss_vector=FULL_VECTOR,
    )

    def worker(i: int) -> int:
        db = SessionLocal()
        try:
            principal = type("P", (), {"principal_type": "key", "key_id": key_id, "display_name": "x"})()
            ticket = create_ticket(
                project_id,
                TicketIn(title=f"并发-{i}", cvss_vector=FULL_VECTOR),
                principal=principal,
                db=db,
            )
            return ticket.seq
        finally:
            db.close()

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
        seqs = sorted(pool.map(worker, range(20)))

    assert seqs == list(range(1, 21)), f"编号必须唯一且连续：{seqs}"


async def test_archived_project_rejects_creation(client, db):
    from app.models import PROJECT_ARCHIVED

    admin = create_admin(db)
    project = create_project(db, status=PROJECT_ARCHIVED)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)
    _auth(client, key_session(db, key))

    resp = await client.post(f"/api/projects/{project.id}/tickets", json=_payload())
    assert resp.status_code == 403
