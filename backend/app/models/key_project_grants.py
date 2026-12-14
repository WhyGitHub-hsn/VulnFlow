"""授权关系（data-model.md）：key ↔ 项目多对多；移除授权 = 删行。"""

import uuid

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_uuid, utcnow


class KeyProjectGrant(Base):
    __tablename__ = "key_project_grants"
    __table_args__ = (UniqueConstraint("key_id", "project_id", name="uq_key_project"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    key_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("api_keys.id"), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    granted_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    granted_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    api_key: Mapped["ApiKey"] = relationship(back_populates="grants")  # type: ignore[name-defined]  # noqa: F821
