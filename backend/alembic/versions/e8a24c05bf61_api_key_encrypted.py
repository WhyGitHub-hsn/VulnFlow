"""api_keys 增加 key_encrypted（Fernet 加密明文，供管理员回查完整 key）。

Revision ID: e8a24c05bf61
Revises: d5e19f3c8a27
Create Date: 2026-12-16
"""

from alembic import op
import sqlalchemy as sa

revision = "e8a24c05bf61"
down_revision = "d5e19f3c8a27"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("key_encrypted", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("api_keys", "key_encrypted")
