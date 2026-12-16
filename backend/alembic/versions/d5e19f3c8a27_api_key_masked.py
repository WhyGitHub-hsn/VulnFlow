"""api_keys 增加脱敏标识 key_masked（明文永不入库，仅记录前后片段供列表辨识）。

Revision ID: d5e19f3c8a27
Revises: c3d8e71a52b4
Create Date: 2026-12-16
"""

from alembic import op
import sqlalchemy as sa

revision = "d5e19f3c8a27"
down_revision = "c3d8e71a52b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("key_masked", sa.String(length=50), nullable=True))


def downgrade() -> None:
    op.drop_column("api_keys", "key_masked")
