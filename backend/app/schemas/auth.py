"""认证相关 schema（contracts/api.md §1）。"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AdminLoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class KeyLoginIn(BaseModel):
    key: str = Field(min_length=1, max_length=100)


class ProjectBrief(BaseModel):
    id: uuid.UUID
    name: str
    operation_level: str = "edit_delete"  # edit_delete / edit / view


class MeOut(BaseModel):
    principal: str  # admin | key
    display_name: str
    projects: list[ProjectBrief] = []
    redirect_project_id: uuid.UUID | None = None
    expires_at: datetime | None = None
