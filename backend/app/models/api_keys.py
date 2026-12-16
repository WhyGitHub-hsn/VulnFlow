"""临时 key = 测试人员身份凭证（data-model.md / research D-07）。

明文 `vf_<32位base62>` 永不入库，仅存 SHA-256 摘要；派生态 expired 由 expires_at 时间推算。
"""

import uuid

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_uuid, utcnow

KEY_ACTIVE = "active"
KEY_REVOKED = "revoked"


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    # 脱敏标识（vf_xxxx****xxxx）：签发时记录，供列表辨识；明文永不入库
    key_masked: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # Fernet 加密的 key 明文：供管理员回查（KEY_ENCRYPTION_KEY 配置变更后不可解）
    key_encrypted: Mapped[str | None] = mapped_column(String(500), nullable=True)
    issued_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    expires_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=KEY_ACTIVE)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    revoked_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # 记录删除（软删）：仅已吊销/已过期可删；历史工单的提交人显示仍依赖本行
    deleted_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)

    grants: Mapped[list["KeyProjectGrant"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="api_key", cascade="all, delete-orphan"
    )
