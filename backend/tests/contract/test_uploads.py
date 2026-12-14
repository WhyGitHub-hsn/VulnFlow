"""T026：上传契约——大小/魔数校验、鉴权读取、访问控制（FR-023、D-08）。"""

import hashlib

import pytest

from app.core.security import sha256_hex
from app.models import Upload
from tests.factories import (
    admin_session,
    create_admin,
    create_key,
    create_project,
    grant,
    key_session,
)

pytestmark = pytest.mark.asyncio

PNG_MAGIC = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _make_env(db, archived=False):
    from app.models import PROJECT_ACTIVE, PROJECT_ARCHIVED

    admin = create_admin(db)
    project = create_project(db, status=PROJECT_ARCHIVED if archived else PROJECT_ACTIVE)
    key, _plain = create_key(db, admin, display_name="张三")
    other, _plain2 = create_key(db, admin, display_name="李四")
    grant(db, key, project, admin)
    grant(db, other, project, admin)
    return admin, project, key, other


async def test_upload_success_returns_id(client, db):
    _admin, project, key, _other = await _make_env(db)
    _auth(client, key_session(db, key))

    resp = await client.post(
        f"/api/projects/{project.id}/uploads",
        files={"file": ("step1.png", PNG_MAGIC, "image/png")},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["original_name"] == "step1.png"
    assert body["size_bytes"] == len(PNG_MAGIC)


async def test_oversize_rejected(client, db):
    _admin, project, key, _other = await _make_env(db)
    _auth(client, key_session(db, key))

    big = PNG_MAGIC + b"0" * (5 * 1024 * 1024)
    resp = await client.post(
        f"/api/projects/{project.id}/uploads",
        files={"file": ("big.png", big, "image/png")},
    )
    assert resp.status_code == 400
    assert "5MB" in resp.json()["detail"]


async def test_fake_png_rejected_by_magic(client, db):
    _admin, project, key, _other = await _make_env(db)
    _auth(client, key_session(db, key))

    resp = await client.post(
        f"/api/projects/{project.id}/uploads",
        files={"file": ("fake.png", b"<html>not an image</html>", "image/png")},
    )
    assert resp.status_code == 400
    assert "png/jpg/webp/gif" in resp.json()["detail"]


async def test_authed_read_and_isolation(client, db):
    admin, project, key, other = await _make_env(db)
    _auth(client, key_session(db, key))
    upload_id = (
        await client.post(
            f"/api/projects/{project.id}/uploads",
            files={"file": ("a.png", PNG_MAGIC, "image/png")},
        )
    ).json()["upload_id"]

    # 本人可读
    _auth(client, key_session(db, key))
    assert (await client.get(f"/api/uploads/{upload_id}")).status_code == 200

    # 他 key 不可读（404 与不存在同响应）
    _auth(client, key_session(db, other))
    assert (await client.get(f"/api/uploads/{upload_id}")).status_code == 404

    # 未登录不可读
    client.cookies.clear()
    assert (await client.get(f"/api/uploads/{upload_id}")).status_code == 401

    # 管理员可读
    _auth(client, admin_session(db, admin))
    assert (await client.get(f"/api/uploads/{upload_id}")).status_code == 200


async def test_orphan_upload_readable_only_by_uploader(client, db):
    """暂挂（未关联工单）图片：仅上传者本人可见。"""
    _admin, project, key, other = await _make_env(db)
    _auth(client, key_session(db, key))
    upload_id = (
        await client.post(
            f"/api/projects/{project.id}/uploads",
            files={"file": ("b.png", PNG_MAGIC, "image/png")},
        )
    ).json()["upload_id"]

    _auth(client, key_session(db, other))
    assert (await client.get(f"/api/uploads/{upload_id}")).status_code == 404
