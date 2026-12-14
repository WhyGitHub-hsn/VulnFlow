"""key 与授权 schema（contracts/api.md §3）。"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class IssueKeyIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=100)
    expires_days: int = Field(default=7, ge=1, le=365)
    extra_project_ids: list[uuid.UUID] = []


class KeyCreatedOut(BaseModel):
    key_id: uuid.UUID
    display_name: str
    created_at: datetime
    expires_at: datetime
    granted_project_ids: list[uuid.UUID]
    plaintext_key: str
    login_url: str


class KeyAdjustIn(BaseModel):
    project_id: uuid.UUID
    action: str

    @field_validator("action")
    @classmethod
    def _action(cls, v: str) -> str:
        if v not in ("grant", "revoke"):
            raise ValueError("action 必须为 grant 或 revoke")
        return v


class KeyOut(BaseModel):
    id: uuid.UUID
    display_name: str
    status: str  # active / revoked / expired（派生）
    expires_at: datetime
    created_at: datetime
    project_ids: list[uuid.UUID] = []


class GrantResultOut(BaseModel):
    key_id: uuid.UUID
    granted_project_ids: list[uuid.UUID]
