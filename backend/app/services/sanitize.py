"""富文本 HTML 白名单消毒（T029 / research D-08）。

输入为 Tiptap 产物；仅保留受限标签集合，文本一律转义；
img 仅接受合法 data-upload-id 并重写 src 为鉴权接口；
a 仅接受 http/https href。
外链/事件属性/其他标签全部剥除。

标签集合即 Word 报告转换契约：h1-h3/p/ul/ol/li/pre>code/strong/em/
u/s/del/a/blockquote/hr/img 与 docx 样式映射一一对应，勿随意扩充。
"""

import re
from html import escape
from html.parser import HTMLParser

ALLOWED_TAGS = {
    "p", "br", "ul", "ol", "li", "strong", "em", "code", "pre", "blockquote",
    "h1", "h2", "h3", "u", "s", "del", "hr", "a",
}
VOID_TAGS = {"br", "hr"}
DROP_WITH_CONTENT = {"script", "style"}
UPLOAD_ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
SAFE_HREF_RE = re.compile(r"^https?://[^\s\"'<>]+$", re.IGNORECASE)


class _Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self._drop_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._drop_depth:
            if tag in DROP_WITH_CONTENT:
                self._drop_depth += 1
            return
        if tag in DROP_WITH_CONTENT:
            self._drop_depth = 1
            return
        if tag == "img":
            upload_id = dict(attrs).get("data-upload-id")
            if upload_id and UPLOAD_ID_RE.match(upload_id):
                self.out.append(f'<img data-upload-id="{upload_id}" src="/api/uploads/{upload_id}">')
            return
        if tag == "a":
            href = (dict(attrs).get("href") or "").strip()
            if SAFE_HREF_RE.match(href):
                self.out.append(f'<a href="{escape(href)}">')
            else:
                self.out.append("<a>")
            return
        if tag in ALLOWED_TAGS:
            self.out.append(f"<{tag}>" if tag not in VOID_TAGS else "<hr>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in VOID_TAGS:
            self.out.append("<br>" if tag == "br" else "<hr>")
        else:
            self.handle_starttag(tag, attrs)
            if tag in ALLOWED_TAGS and tag not in VOID_TAGS:
                self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if self._drop_depth:
            if tag in DROP_WITH_CONTENT:
                self._drop_depth -= 1
            return
        if tag in ALLOWED_TAGS and tag not in VOID_TAGS:
            self.out.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self._drop_depth and data:
            self.out.append(escape(data))

    def result(self) -> str:
        return "".join(self.out)


def sanitize_steps_html(html: str | None) -> str:
    """消毒任意富文本字段（复现步骤/描述/位置/payload 共用同一白名单）。"""
    if not html:
        return ""
    parser = _Sanitizer()
    parser.feed(html)
    parser.close()
    return parser.result()


def extract_upload_ids(html: str) -> list[str]:
    """提取消毒后 HTML 中引用的 upload id（用于回填 uploads.ticket_id）。

    内层 findall 取出全部 id 后逐个校验格式；此前「join 后用 ^$ 锚点整串匹配」
    的写法在同一图片出现于多个字段时必然失配，导致回链与越权剥除双双失效。
    """
    ids = re.findall(r'data-upload-id="([^"]+)"', html)
    seen: dict[str, None] = {}
    for i in ids:
        if UPLOAD_ID_RE.match(i):
            seen.setdefault(i, None)
    return list(seen)
