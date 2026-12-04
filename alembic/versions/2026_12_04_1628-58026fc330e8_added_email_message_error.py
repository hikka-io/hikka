"""Added email message error

Revision ID: 58026fc330e8
Revises: ee6bc197fcc9
Create Date: 2026-12-04 16:28:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "58026fc330e8"
down_revision = "ee6bc197fcc9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "service_email_messages",
        sa.Column("error", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("service_email_messages", "error")
