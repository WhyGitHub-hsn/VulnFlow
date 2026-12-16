"""key 与授权 schema（contracts/api.md §3）。"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator


class GrantIn(BaseModel):
    """签发时的单项目授权（含操作授权级别）。"""

    project_id: uuid.UUID
    operation_level: str = "edit_delete"

    @field_validator("operation_level")
    @classmethod
    def _level(cls, v: str) -> str:
        if v not in ("edit_delete", "edit", "view"):
            raise ValueError("operation_level 必须为 edit_delete / edit / view")
        return v


class IssueKeyIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=100)
    expires_days: int = Field(default=7, ge=1, le=365)
    extra_project_ids: list[uuid.UUID] = []
    # 新用法：直接给全量授权（含级别）；提供时忽略 extra_project_ids（级别默认 edit_delete）
    grants: list[GrantIn] | None = None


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
    operation_level: str | None = None

    @field_validator("action")
    @classmethod
    def _action(cls, v: str) -> str:
        if v not in ("grant", "revoke", "set_level"):
            raise ValueError("action 必须为 grant / revoke / set_level")
        return v

    @model_validator(mode="after")
    def _level_required(self) -> "KeyAdjustIn":
        if self.action in ("grant", "set_level"):
            if self.operation_level is not None and self.operation_level not in (
                "edit_delete",
                "edit",
                "view",
            ):
                raise ValueError("operation_level 必须为 edit_delete / edit / view")
            if self.action == "set_level" and self.operation_level is None:
                raise ValueError("set_level 需要提供 operation_level")
        return self


class GrantLevelOut(BaseModel):
    project_id: uuid.UUID
    operation_level: str


class KeyOut(BaseModel):
    id: uuid.UUID
    display_name: str
    status: str  # active / revoked / expired（派生）
    expires_at: datetime
    created_at: datetime
    key_masked: str | None = None  # 脱敏标识（vf_xxxx****xxxx）
    project_ids: list[uuid.UUID] = []
    project_grants: list[GrantLevelOut] = []


class GrantResultOut(BaseModel):
    key_id: uuid.UUID
    granted_project_ids: list[uuid.UUID]
