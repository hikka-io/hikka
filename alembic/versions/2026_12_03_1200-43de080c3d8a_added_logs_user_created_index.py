"""Added logs user created index

Revision ID: 43de080c3d8a
Revises: 88db6b481617
Create Date: 2026-12-03 12:00:00.000000

"""

from alembic import op


# revision identifiers, used by Alembic.
revision = "43de080c3d8a"
down_revision = "88db6b481617"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_service_logs_user_id_created",
        "service_logs",
        ["user_id", "created"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_service_logs_user_id_created",
        table_name="service_logs",
    )
