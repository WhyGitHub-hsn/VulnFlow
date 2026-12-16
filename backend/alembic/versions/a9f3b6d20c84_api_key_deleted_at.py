"""api_keys 增加 deleted_at（key 记录软删：仅已吊销/已过期可删）。

Revision ID: a9f3b6d20c84
Revises: e8a24c05bf61
Create Date: 2026-12-16
"""

from alembic import op
import sqlalchemy as sa

revision = "a9f3b6d20c84"
down_revision = "e8a24c05bf61"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("api_keys", "deleted_at")
