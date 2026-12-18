"""工单 schema（contracts/api.md §4）。客户端提交的 cvss_score/severity 一律忽略。

meta（002）：嵌套对象；In 侧字段可空由服务端校验器统一给 400 中文逐字段提示，
Out 侧新建单为提交时快照、存量单为 None。
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class TicketMetaIn(BaseModel):
    """校验交给 services.meta.validate_meta（统一 400/422 文案）。"""

    source: str | None = None
    type: str | None = None
    product: str | None = None
    version: str | None = None
    product_ssg: str | None = None


class TicketMetaOut(BaseModel):
    source: str
    type: str
    product: str
    version: str
    product_ssg: str


class TicketIn(BaseModel):
    target: str | None = Field(default=None, max_length=500)
    title: str = Field(min_length=1, max_length=300)
    cvss_vector: str = Field(min_length=1, max_length=100)
    description: str | None = None
    location: str | None = Field(default=None, max_length=1000)
    trigger_condition: str | None = None
    payload: str | None = None
    steps_html: str | None = None
    fix_suggestion: str | None = None
    meta: TicketMetaIn | None = None


class TicketOut(BaseModel):
    id: uuid.UUID
    seq: int
    seq_label: str
    project_id: uuid.UUID
    target: str | None
    title: str
    cvss_vector: str
    cvss_score: float
    severity: str
    description: str | None
    location: str | None
    trigger_condition: str | None
    payload: str | None
    steps_html: str | None
    fix_suggestion: str | None
    meta: TicketMetaOut | None
    created_at: datetime
    updated_at: datetime
    created_by: dict  # {key_id, display_name}
