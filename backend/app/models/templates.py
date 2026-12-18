"""模板（002 data-model.md）：项目内 meta 五字段的可复用快照。

属主双可空 FK + CHECK 恰好其一非空（同 sessions 表先例）：
- owner_admin_id → 管理员项目级模板（全员可用）
- owner_key_id   → 测试人员个人模板（is_shared=true 时同项目可用）

工单 meta 是独立列快照，与模板零引用——模板改/删/共享变化/属主 key 失效均不影响已提交工单。
"""

import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_uuid, utcnow
from app.models.tickets import (
    META_PRODUCT_MAX,
    META_PRODUCT_SSG_MAX,
    META_VERSION_MAX,
)

SCOPE_PROJECT = "project"  # 管理员项目级
SCOPE_PERSONAL = "personal"  # 测试人员个人（shared 区分是否已共享）


class Template(Base):
    __tablename__ = "templates"
    __table_args__ = (
        CheckConstraint(
            "(owner_admin_id IS NULL) != (owner_key_id IS NULL)",
            name="ck_template_owner_exactly_one",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    owner_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admin_users.id"), nullable=True
    )
    owner_key_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("api_keys.id"), nullable=True)
    is_shared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # meta 五列与 tickets 同构；模板创建走同一服务端校验，实际恒非空
    meta_source: Mapped[str] = mapped_column(String(20), nullable=False)
    meta_type: Mapped[str] = mapped_column(String(20), nullable=False)
    meta_product: Mapped[str] = mapped_column(String(META_PRODUCT_MAX), nullable=False)
    meta_version: Mapped[str] = mapped_column(String(META_VERSION_MAX), nullable=False)
    meta_product_ssg: Mapped[str] = mapped_column(String(META_PRODUCT_SSG_MAX), nullable=False)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    project: Mapped["Project"] = relationship()  # type: ignore[name-defined]  # noqa: F821

    @property
    def scope(self) -> str:
        return SCOPE_PROJECT if self.owner_admin_id is not None else SCOPE_PERSONAL
