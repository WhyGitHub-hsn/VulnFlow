"""富文本字段契约：描述/位置/payload 的消毒、越权图片剥除、纯文本兼容。"""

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

VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _create_ticket(client, project, **fields):
    resp = await client.post(
        f"/api/projects/{project.id}/tickets",
        json={"title": "富文本测试", "cvss_vector": VECTOR, **fields},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_xss_and_whitelist(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key, _ = create_key(db, admin)
    grant(db, key, project, admin)
    _auth(client, key_session(db, key))

    ticket = await _create_ticket(
        client,
        project,
        description='<script>alert(1)</script><p>正常描述</p><a href="javascript:evil()">点</a>'
        '<a href="https://example.com/cve">参考</a><u>下划线</u><hr>',
        payload="<p onclick='x()'>payload 内容</p>",
        location="/api/search<b>参数</b>q",  # 不以 < 开头 → 纯文本原样保留
    )

    desc = ticket["description"]
    assert "<script>" not in desc and "alert" not in desc
    assert "<p>正常描述</p>" in desc
    assert '<a href="https://example.com/cve">参考</a>' in desc
    assert 'href="javascript' not in desc and "<a>点</a>" in desc
    assert "<u>下划线</u>" in desc and "<hr>" in desc
    # payload：onclick 属性剥除，内容保留
    assert ticket["payload"] == "<p>payload 内容</p>"
    # location：纯文本原样
    assert ticket["location"] == "/api/search<b>参数</b>q"


async def test_foreign_upload_image_stripped(client, db):
    admin = create_admin(db)
    project = create_project(db)
    key_a, _ = create_key(db, admin, display_name="甲")
    key_b, _ = create_key(db, admin, display_name="乙")
    grant(db, key_a, project, admin)
    grant(db, key_b, project, admin)

    _auth(client, key_session(db, key_a))
    up = (
        await client.post(
            f"/api/projects/{project.id}/uploads",
            files={"file": ("a.png", PNG_MAGIC, "image/png")},
        )
    ).json()
    foreign_img = f'<img data-upload-id="{up["upload_id"]}" src="/api/uploads/{up["upload_id"]}">'

    # 乙引用甲的图片 → 剥除
    _auth(client, key_session(db, key_b))
    ticket_b = await _create_ticket(
        client, project, description=f"<p>偷图</p>{foreign_img}"
    )
    assert "data-upload-id" not in ticket_b["description"]
    assert "<p>偷图</p>" in ticket_b["description"]

    # 甲引用自己的图片 → 保留并回链 ticket
    _auth(client, key_session(db, key_a))
    ticket_a = await _create_ticket(
        client, project, description=f"<p>我的截图</p>{foreign_img}"
    )
    assert f'data-upload-id="{up["upload_id"]}"' in ticket_a["description"]
    _auth(client, admin_session(db, admin))
    from app.models import Upload

    row = db.get(Upload, up["upload_id"])
    assert row is not None and str(row.ticket_id) == ticket_a["id"]
