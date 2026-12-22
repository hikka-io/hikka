"""Added user flags

Revision ID: 7d2f9b60ae41
Revises: c4a7e1d95b32
Create Date: 2026-12-22 18:00:00.000000

"""

from sqlalchemy.dialects import postgresql
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "7d2f9b60ae41"
down_revision = "c4a7e1d95b32"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "service_users",
        sa.Column(
            "flags",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )

    # Users who already made their summary public
    op.execute(
        """
        UPDATE service_users SET flags = '["year-summary-2026"]'
        FROM service_digests
        WHERE service_digests.user_id = service_users.id
            AND service_digests.name = 'year-summary-2026'
            AND NOT service_digests.private
        """
    )


def downgrade() -> None:
    op.drop_column("service_users", "flags")
