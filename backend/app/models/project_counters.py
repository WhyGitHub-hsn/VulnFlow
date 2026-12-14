"""项目工单序号计数器（data-model.md / research D-09）：行锁分配，只增不减。"""

import uuid

from sqlalchemy import BigInteger, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ProjectCounter(Base):
    __tablename__ = "project_counters"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id"), primary_key=True
    )
    next_seq: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1)
