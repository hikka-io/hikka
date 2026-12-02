"""Added sync pipeline tables

Revision ID: 88db6b481617
Revises: 98465307869a
Create Date: 2026-12-02 12:00:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "88db6b481617"
down_revision = "98465307869a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "service_system_timestamps",
        sa.Column("last_log_id", sa.Uuid(), nullable=True),
    )

    op.create_table(
        "service_sync_failures",
        sa.Column("log_id", sa.Uuid(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("error", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created", sa.DateTime(), nullable=False),
        sa.Column("updated", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["log_id"], ["service_logs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_service_sync_failures_log_action",
        "service_sync_failures",
        ["log_id", "action"],
        unique=True,
    )

    op.create_table(
        "service_sync_updates",
        sa.Column("retry_after", sa.DateTime(), nullable=True),
        sa.Column("error", sa.String(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created", sa.DateTime(), nullable=False),
        sa.Column("updated", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_service_sync_updates_name_key",
        "service_sync_updates",
        ["name", "key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_service_sync_updates_name_key",
        table_name="service_sync_updates",
    )

    op.drop_table("service_sync_updates")

    op.drop_index(
        "ix_service_sync_failures_log_action",
        table_name="service_sync_failures",
    )

    op.drop_table("service_sync_failures")
    op.drop_column("service_system_timestamps", "last_log_id")
