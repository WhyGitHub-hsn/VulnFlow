"""项目 schema（contracts/api.md §2）。"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    remark: str | None = None


class ProjectOut(BaseModel):
    id: uuid.UUID
    name: str
    remark: str | None
    status: str
    created_at: datetime
    ticket_count: int = 0
    active_key_count: int = 0


class ArchiveIn(BaseModel):
    archive: bool
