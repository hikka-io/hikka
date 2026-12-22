"""Added comment containers

Revision ID: c4a7e1d95b32
Revises: 5e81feccc7c1
Create Date: 2026-12-22 12:00:00.000000

"""

from sqlalchemy.dialects import postgresql
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "c4a7e1d95b32"
down_revision = "5e81feccc7c1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "service_comment_containers",
        sa.Column("container_type", sa.String(length=64), nullable=False),
        sa.Column(
            "data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("comments_count_pagination", sa.Integer(), nullable=False),
        sa.Column("comments_count", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(), nullable=False),
        sa.Column("updated", sa.DateTime(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["service_users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_comment_containers_lookup",
        "service_comment_containers",
        ["user_id", "name"],
        postgresql_nulls_not_distinct=True,
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_comment_containers_lookup",
        table_name="service_comment_containers",
    )

    op.drop_table("service_comment_containers")
