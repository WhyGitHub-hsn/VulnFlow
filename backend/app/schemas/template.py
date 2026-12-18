"""模板 schema（contracts/api.md §2）。

In 侧 meta 复用 TicketMetaIn（校验统一走 services.meta）；Out 侧 scope/shared/
created_by/is_mine/can_edit/can_delete 由路由层按权限矩阵派生填充。
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.ticket import TicketMetaIn, TicketMetaOut


class TemplateIn(BaseModel):
    name: str = Field(default=None, max_length=100)  # 服务端校验 strip 非空
    shared: bool = False
    meta: TicketMetaIn | None = None


class TemplatePatchIn(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    shared: bool | None = None
    meta: TicketMetaIn | None = None


class TemplateOut(BaseModel):
    id: uuid.UUID
    name: str
    scope: str  # project | personal
    shared: bool
    meta: TicketMetaOut
    created_by: dict  # {type: admin|key, id, display_name}
    is_mine: bool
    can_edit: bool  # = is_mine（contracts §2）
    can_delete: bool  # = is_mine || admin
    created_at: datetime
    updated_at: datetime
