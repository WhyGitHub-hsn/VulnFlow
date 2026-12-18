"""工单（data-model.md）：项目内自增编号，无状态流转；payload 原样存储。

meta 五列（002）为提交时刻值快照，与模板零引用——模板变化不影响已提交工单。
"""

import uuid

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_uuid, utcnow

SEVERITY_LOW = "low"
SEVERITY_MEDIUM = "medium"
SEVERITY_HIGH = "high"
SEVERITY_CRITICAL = "critical"

SEVERITY_LABELS_ZH = {
    SEVERITY_LOW: "低",
    SEVERITY_MEDIUM: "中",
    SEVERITY_HIGH: "高",
    SEVERITY_CRITICAL: "严重",
}

# ---------------- meta（002）：码稳定存英文，中文文案经标签映射 ----------------

META_SOURCE_INDEPENDENT = "independent"  # 独立测评（本期唯一合法值）

META_SOURCES = (META_SOURCE_INDEPENDENT,)
META_SOURCE_LABELS_ZH = {
    META_SOURCE_INDEPENDENT: "独立测评",
}

META_TYPE_PENTEST = "pentest"  # 渗透测试
META_TYPE_ASSESSMENT = "assessment"  # 安全评估

META_TYPES = (META_TYPE_PENTEST, META_TYPE_ASSESSMENT)
META_TYPE_LABELS_ZH = {
    META_TYPE_PENTEST: "渗透测试",
    META_TYPE_ASSESSMENT: "安全评估",
}

# 自由输入字段长度上限（data-model.md；校验判空用 strip、存储不 strip）
META_PRODUCT_MAX = 300
META_VERSION_MAX = 300
META_PRODUCT_SSG_MAX = 200


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (UniqueConstraint("project_id", "seq", name="uq_ticket_project_seq"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by_key_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("api_keys.id"), nullable=False)
    target: Mapped[str | None] = mapped_column(String(500), nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    cvss_vector: Mapped[str] = mapped_column(String(100), nullable=False)
    cvss_score: Mapped[float] = mapped_column(Numeric(3, 1), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    steps_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 触发条件 / 修复建议：与四个既有富文本字段同款（Tiptap 产物 + 白名单消毒）
    trigger_condition: Mapped[str | None] = mapped_column(Text, nullable=True)
    fix_suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)
    # meta 五列：DB 层可空（存量工单为 NULL），应用层对新建/编辑强制必填（research D-4）
    meta_source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    meta_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    meta_product: Mapped[str | None] = mapped_column(String(300), nullable=True)
    meta_version: Mapped[str | None] = mapped_column(String(300), nullable=True)
    meta_product_ssg: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    project: Mapped["Project"] = relationship()  # type: ignore[name-defined]  # noqa: F821
    created_by: Mapped["ApiKey"] = relationship()  # type: ignore[name-defined]  # noqa: F821

    @property
    def seq_label(self) -> str:
        return f"#{self.seq:03d}"
