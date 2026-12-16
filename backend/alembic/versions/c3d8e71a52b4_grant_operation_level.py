"""授权关系增加操作授权列 operation_level（可编辑和删除/仅编辑/仅浏览）。

Revision ID: c3d8e71a52b4
Revises: 3a95e36a3fc7
Create Date: 2026-12-16
"""

from alembic import op
import sqlalchemy as sa

revision = "c3d8e71a52b4"
down_revision = "3a95e36a3fc7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "key_project_grants",
        sa.Column(
            "operation_level",
            sa.String(length=20),
            nullable=False,
            server_default="edit_delete",
        ),
    )


def downgrade() -> None:
    op.drop_column("key_project_grants", "operation_level")
