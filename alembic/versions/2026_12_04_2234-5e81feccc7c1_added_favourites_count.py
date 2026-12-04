"""Added favourites count

Revision ID: 5e81feccc7c1
Revises: 58026fc330e8
Create Date: 2026-12-04 22:34:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "5e81feccc7c1"
down_revision = "58026fc330e8"
branch_labels = None
depends_on = None


tables = [
    "service_content_anime",
    "service_content_manga",
    "service_content_novel",
    "service_content_characters",
    "service_content_people",
    "service_collections",
]


def upgrade() -> None:
    for table in tables:
        op.add_column(
            table,
            sa.Column(
                "favourites_count",
                sa.Integer(),
                server_default="0",
                nullable=False,
            ),
        )


def downgrade() -> None:
    for table in tables:
        op.drop_column(table, "favourites_count")
