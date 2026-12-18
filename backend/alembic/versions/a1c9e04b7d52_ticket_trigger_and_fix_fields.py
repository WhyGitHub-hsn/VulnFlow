"""工单新增触发条件与修复建议两个富文本字段（用户需求增量，随 002 交付）。

与 description/location/payload/steps_html 同款：Text 可空、Tiptap 产物、
入库前走同一消毒白名单（services/sanitize.py）。

Revision ID: a1c9e04b7d52
Revises: f7b21c94ad33
Create Date: 2026-12-18
"""

from alembic import op
import sqlalchemy as sa

revision = "a1c9e04b7d52"
down_revision = "f7b21c94ad33"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tickets", sa.Column("trigger_condition", sa.Text(), nullable=True))
    op.add_column("tickets", sa.Column("fix_suggestion", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("tickets", "fix_suggestion")
    op.drop_column("tickets", "trigger_condition")
