"""工单 meta 五列与 templates 模板表（002-ticket-meta-templates）。

tickets meta 列 DB 层可空（存量工单 NULL，应用层必填）；templates 属主双 FK + CHECK
恰好其一非空（research D-1/D-4/D-5）。

Revision ID: f7b21c94ad33
Revises: a9f3b6d20c84
Create Date: 2026-12-18
"""

from alembic import op
import sqlalchemy as sa

revision = "f7b21c94ad33"
down_revision = "a9f3b6d20c84"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tickets", sa.Column("meta_source", sa.String(length=20), nullable=True))
    op.add_column("tickets", sa.Column("meta_type", sa.String(length=20), nullable=True))
    op.add_column("tickets", sa.Column("meta_product", sa.String(length=300), nullable=True))
    op.add_column("tickets", sa.Column("meta_version", sa.String(length=300), nullable=True))
    op.add_column("tickets", sa.Column("meta_product_ssg", sa.String(length=200), nullable=True))
    op.create_table(
        "templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("owner_admin_id", sa.Uuid(), nullable=True),
        sa.Column("owner_key_id", sa.Uuid(), nullable=True),
        sa.Column("is_shared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("meta_source", sa.String(length=20), nullable=False),
        sa.Column("meta_type", sa.String(length=20), nullable=False),
        sa.Column("meta_product", sa.String(length=300), nullable=False),
        sa.Column("meta_version", sa.String(length=300), nullable=False),
        sa.Column("meta_product_ssg", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["owner_admin_id"], ["admin_users.id"]),
        sa.ForeignKeyConstraint(["owner_key_id"], ["api_keys.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "(owner_admin_id IS NULL) != (owner_key_id IS NULL)",
            name="ck_template_owner_exactly_one",
        ),
    )


def downgrade() -> None:
    op.drop_table("templates")
    for column in ("meta_product_ssg", "meta_version", "meta_product", "meta_type", "meta_source"):
        op.drop_column("tickets", column)
