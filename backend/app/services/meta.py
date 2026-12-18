"""meta 校验（002 research D-3/D-4）：码字段白名单 + 自由字段「判空不改写」。

服务端对三个自由输入字段零改写——不 strip、不转大小写、不截断（FR-004/SC-003）；
必填判空用 strip() 仅影响放行与否，不改变存储值；超长 422 拒绝并逐字段提示。
"""

from fastapi import HTTPException
from pydantic import BaseModel

from app.models.tickets import (
    META_PRODUCT_MAX,
    META_PRODUCT_SSG_MAX,
    META_SOURCES,
    META_TYPES,
    META_VERSION_MAX,
)

_LENGTH_RULES = (
    ("product", "meta.product", META_PRODUCT_MAX),
    ("version", "meta.version", META_VERSION_MAX),
    ("product_ssg", "meta.product_ssg", META_PRODUCT_SSG_MAX),
)


def validate_meta(meta: object) -> dict[str, str]:
    """校验并展开 meta 为 tickets 列字典；值原样返回（不做任何规范化）。"""
    if isinstance(meta, BaseModel):  # Pydantic v2 schema 入口（TicketIn.meta / TemplateIn.meta）
        meta = meta.model_dump()
    if not isinstance(meta, dict):
        raise HTTPException(status_code=400, detail="meta 不能为空")
    missing = [name for name in ("source", "type", "product", "version", "product_ssg") if meta.get(name) is None]
    if missing:
        raise HTTPException(status_code=400, detail=f"meta 缺少字段：{'、'.join(missing)}")

    if meta["source"] not in META_SOURCES:
        raise HTTPException(status_code=400, detail="meta.source 仅支持：independent（独立测评）")
    if meta["type"] not in META_TYPES:
        raise HTTPException(status_code=400, detail="meta.type 仅支持：pentest（渗透测试）/ assessment（安全评估）")

    for key, label, max_len in _LENGTH_RULES:
        value = meta[key]
        if not isinstance(value, str) or not value.strip():
            raise HTTPException(status_code=400, detail=f"{label} 不能为空")
        if len(value) > max_len:
            raise HTTPException(status_code=422, detail=f"{label} 超过 {max_len} 字符上限")

    return {
        "meta_source": meta["source"],
        "meta_type": meta["type"],
        "meta_product": meta["product"],
        "meta_version": meta["version"],
        "meta_product_ssg": meta["product_ssg"],
    }
