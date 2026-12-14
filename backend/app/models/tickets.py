"""工单（data-model.md）：项目内自增编号，无状态流转；payload 原样存储。"""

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
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    project: Mapped["Project"] = relationship()  # type: ignore[name-defined]  # noqa: F821
    created_by: Mapped["ApiKey"] = relationship()  # type: ignore[name-defined]  # noqa: F821

    @property
    def seq_label(self) -> str:
        return f"#{self.seq:03d}"
