"""T008（002 US1）：工单 meta 契约——必填逐字段、原样保留、超长拒绝、编辑、存量 null。"""

import pytest

from tests.factories import (
    admin_session,
    create_admin,
    create_key,
    create_project,
    grant,
    key_session,
)

pytestmark = pytest.mark.asyncio

FULL_VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"

META = {
    "source": "independent",
    "type": "pentest",
    "product": "ZXEDM iEMS",
    "version": "ElasticNet_UME_R32_V16.26.32.05",
    "product_ssg": "万建民10336477",
}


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
        "title": "后台弱口令",
        "cvss_vector": FULL_VECTOR,
        "meta": dict(META),
    }
    body.update(overrides)
    return body


# ---------------- 必填校验：400 逐字段中文提示 ----------------


async def test_missing_meta_rejected(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    body = _payload()
    del body["meta"]
    resp = await client.post(f"/api/projects/{project.id}/tickets", json=body)
    assert resp.status_code == 400
    assert "meta" in resp.json()["detail"]


@pytest.mark.parametrize(
    ("mutate", "expect"),
    [
        ({"source": None}, "source"),
        ({"type": None}, "type"),
        ({"product": None}, "product"),
        ({"version": None}, "version"),
        ({"product_ssg": None}, "product_ssg"),
        ({"product": "   "}, "product"),
        ({"version": ""}, "version"),
        ({"product_ssg": "　"}, "product_ssg"),  # 全角空格视为未填写
        ({"type": "audit"}, "type"),
        ({"source": "third_party"}, "source"),
    ],
)
async def test_invalid_meta_fields_rejected_with_field_hint(client, db, mutate, expect):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    meta = dict(META)
    meta.update(mutate)
    resp = await client.post(
        f"/api/projects/{project.id}/tickets", json=_payload(meta=meta)
    )
    assert resp.status_code == 400, resp.text
    assert expect in resp.json()["detail"]


async def test_oversized_product_rejected_not_truncated(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    meta = dict(META, product="A" * 301)
    resp = await client.post(
        f"/api/projects/{project.id}/tickets", json=_payload(meta=meta)
    )
    assert resp.status_code == 422
    assert "meta.product" in resp.json()["detail"]


# ---------------- 原样保留：逐字符一致（含首尾空格/大小写/不可见字符） ----------------


async def test_meta_stored_verbatim(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    meta = dict(
        META,
        product="  ZXEDM iEMS  ",  # 首尾空格必须保留
        version="\tElasticNet_UME_R32_V16.26.32.05\n",  # 制表符/换行原样
        product_ssg="万建民１０３３６４７７ xYz",  # 全角数字 + 大小写混杂
    )
    resp = await client.post(f"/api/projects/{project.id}/tickets", json=_payload(meta=meta))
    assert resp.status_code == 201, resp.text
    got = resp.json()["meta"]
    assert got["product"] == "  ZXEDM iEMS  "
    assert got["version"] == "\tElasticNet_UME_R32_V16.26.32.05\n"
    assert got["product_ssg"] == "万建民１０３３６４７７ xYz"
    assert got["source"] == "independent" and got["type"] == "pentest"

    # 详情（key 本人）与管理员视角读取一致
    ticket_id = resp.json()["id"]
    _auth(client, key_session(db, key))
    assert (await client.get(f"/api/tickets/{ticket_id}")).json()["meta"] == got
    _auth(client, admin_session(db, _admin))
    assert (await client.get(f"/api/tickets/{ticket_id}")).json()["meta"] == got


# ---------------- PATCH 编辑可改 meta ----------------


async def test_patch_updates_meta(client, db):
    _admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    created = (
        await client.post(f"/api/projects/{project.id}/tickets", json=_payload())
    ).json()
    new_meta = dict(META, type="assessment", product="ZXEDM UME")
    resp = await client.patch(
        f"/api/tickets/{created['id']}", json=_payload(meta=new_meta)
    )
    assert resp.status_code == 200, resp.text
    got = resp.json()["meta"]
    assert got["type"] == "assessment" and got["product"] == "ZXEDM UME"

    resp = await client.patch(
        f"/api/tickets/{created['id']}", json=_payload(meta=dict(META, product=None))
    )
    assert resp.status_code == 400
    assert "product" in resp.json()["detail"]


# ---------------- 存量工单：meta=null，详情显示口径为 null ----------------


async def test_legacy_ticket_meta_is_null(client, db):
    admin, project, key = await _make_key_with_project(db)
    _auth(client, key_session(db, key))

    # 直接造一张无 meta 的存量工单（模拟 002 上线前的数据）
    from app.models import Ticket
    from app.services.numbering import allocate_seq

    legacy = Ticket(
        project_id=project.id,
        seq=allocate_seq(db, project.id),
        created_by_key_id=key.id,
        title="存量单",
        cvss_vector=FULL_VECTOR,
        cvss_score=9.8,
        severity="critical",
    )
    db.add(legacy)
    db.commit()

    got = (await client.get(f"/api/tickets/{legacy.id}")).json()
    assert got["meta"] is None
