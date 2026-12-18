"""富文本字段契约：描述/位置/payload 的消毒、越权图片剥除、纯文本兼容。"""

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
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _auth(client, token):
    client.cookies.set("vulnflow_session", token)


async def _create_ticket(client, project, **fields):
    resp = await client.post(
        f"/api/projects/{project.id}/tickets",
        json={"title": "富文本测试", "cvss_vector": VECTOR, "meta": META_OK, **fields},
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
        trigger_condition="<p onmouseover='y()'>需登录后台后访问 /admin</p>",
        fix_suggestion="<p>升级至最新版本</p><img src='https://evil.com/x.png'>",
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
    # 触发条件：属性剥除、内容保留（与四个既有富文本字段同一白名单）
    assert ticket["trigger_condition"] == "<p>需登录后台后访问 /admin</p>"
    # 修复建议：外链图片剥除、语义标签保留
    assert ticket["fix_suggestion"] == "<p>升级至最新版本</p>"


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

    # 乙引用甲的图片 → 剥除（单字段 + 同图多字段两种形态都须剥除）
    _auth(client, key_session(db, key_b))
    ticket_b = await _create_ticket(
        client, project, description=f"<p>偷图</p>{foreign_img}"
    )
    assert "data-upload-id" not in ticket_b["description"]
    assert "<p>偷图</p>" in ticket_b["description"]

    ticket_b2 = await _create_ticket(
        client,
        project,
        description=f"<p>多字段偷图</p>{foreign_img}",
        fix_suggestion=f"<p>这里也偷</p>{foreign_img}",
    )
    assert "data-upload-id" not in ticket_b2["description"]
    assert "data-upload-id" not in ticket_b2["fix_suggestion"]

    # 甲引用自己的图片 → 保留并回链 ticket（新字段同样参与收集：修复建议插图）
    _auth(client, key_session(db, key_a))
    ticket_a = await _create_ticket(
        client,
        project,
        description=f"<p>我的截图</p>{foreign_img}",
        fix_suggestion=f"<p>修复后效果</p>{foreign_img}",
    )
    assert f'data-upload-id="{up["upload_id"]}"' in ticket_a["description"]
    assert f'data-upload-id="{up["upload_id"]}"' in ticket_a["fix_suggestion"]
    _auth(client, admin_session(db, admin))
    from app.models import Upload

    row = db.get(Upload, up["upload_id"])
    assert row is not None and str(row.ticket_id) == ticket_a["id"]
