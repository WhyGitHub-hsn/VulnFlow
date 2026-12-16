"""授权关系（data-model.md）：key ↔ 项目多对多；移除授权 = 删行。

operation_level（操作授权）：key 在项目内的工单操作权限——
  edit_delete：可提交、编辑、删除本人工单（默认，兼容存量授权）
  edit：可提交、编辑本人工单，不可删除
  view：仅浏览，不可提交/编辑/删除
"""

import uuid

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_uuid, utcnow

OP_EDIT_DELETE = "edit_delete"
OP_EDIT = "edit"
OP_VIEW = "view"
OPERATION_LEVELS = (OP_EDIT_DELETE, OP_EDIT, OP_VIEW)


class KeyProjectGrant(Base):
    __tablename__ = "key_project_grants"
    __table_args__ = (UniqueConstraint("key_id", "project_id", name="uq_key_project"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    key_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("api_keys.id"), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    granted_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    granted_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    operation_level: Mapped[str] = mapped_column(
        String(20), nullable=False, default=OP_EDIT_DELETE, server_default=OP_EDIT_DELETE
    )

    api_key: Mapped["ApiKey"] = relationship(back_populates="grants")  # type: ignore[name-defined]  # noqa: F821
