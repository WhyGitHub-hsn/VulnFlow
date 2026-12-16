"""key 回查契约（GET /api/admin/keys/{id}/reveal）——管理员解密取回完整明文。"""

import uuid
from datetime import timedelta

import pytest

from app.models import ApiKey, utcnow
from tests.factories import (
    admin_session,
    create_admin,
    create_key,
    create_project,
    grant,
    key_session,
)

pytestmark = pytest.mark.asyncio


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def test_reveal_roundtrip_and_permissions(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, plaintext = create_key(db, admin)
    grant(db, key, project, admin)

    _auth(client, admin_session(db, admin))
    resp = await client.get(f"/api/admin/keys/{key.id}/reveal")
    assert resp.status_code == 200
    body = resp.json()
    assert body["key"] == plaintext
    assert body["masked"] == f"{plaintext[:7]}****{plaintext[-4:]}"
    # 用回查到的明文登录应成功
    resp = await client.post("/api/auth/key/login", json={"key": body["key"]})
    assert resp.status_code == 200

    # key 身份不可回查
    _auth(client, key_session(db, key))
    resp = await client.get(f"/api/admin/keys/{key.id}/reveal")
    assert resp.status_code == 403


async def test_reveal_legacy_key_unrecoverable(client, db):
    """无加密明文的历史 key：明确提示无法还原。"""
    admin = create_admin(db)
    legacy = ApiKey(
        display_name="远古 key",
        key_hash="a" * 64,
        issued_by=admin.id,
        expires_at=utcnow() + timedelta(days=1),
    )
    db.add(legacy)
    db.commit()

    _auth(client, admin_session(db, admin))
    resp = await client.get(f"/api/admin/keys/{legacy.id}/reveal")
    assert resp.status_code == 404
    assert "无法还原" in resp.json()["detail"]

    # 不存在的 key
    resp = await client.get(f"/api/admin/keys/{uuid.uuid4()}/reveal")
    assert resp.status_code == 404
