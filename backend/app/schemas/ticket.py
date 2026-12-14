"""工单 schema（contracts/api.md §4）。客户端提交的 cvss_score/severity 一律忽略。"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class TicketIn(BaseModel):
    target: str | None = Field(default=None, max_length=500)
    title: str = Field(min_length=1, max_length=300)
    cvss_vector: str = Field(min_length=1, max_length=100)
    description: str | None = None
    location: str | None = Field(default=None, max_length=1000)
    payload: str | None = None
    steps_html: str | None = None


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
    payload: str | None
    steps_html: str | None
    created_at: datetime
    updated_at: datetime
    created_by: dict  # {key_id, display_name}
