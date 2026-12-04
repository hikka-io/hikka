"""Added missing indexes

Revision ID: ee6bc197fcc9
Revises: 43de080c3d8a
Create Date: 2026-12-04 12:00:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "ee6bc197fcc9"
down_revision = "43de080c3d8a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_service_follows_user_id",
        "service_follows",
        ["user_id"],
        unique=False,
    )

    op.create_index(
        "ix_service_schedule_anime_airing_at",
        "service_schedule_anime",
        ["airing_at"],
        unique=False,
    )

    op.create_index(
        "ix_service_reviews_comment_id",
        "service_reviews",
        ["comment_id"],
        unique=False,
    )

    op.create_index(
        "uq_user_oauth_provider_oauth_id",
        "service_user_oauth",
        ["provider", "oauth_id"],
        unique=True,
    )

    op.create_index(
        "ix_service_email_messages_unsent_created",
        "service_email_messages",
        ["created"],
        unique=False,
        postgresql_where=sa.text("NOT sent"),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_service_email_messages_unsent_created",
        table_name="service_email_messages",
        postgresql_where=sa.text("NOT sent"),
    )

    op.drop_index(
        "uq_user_oauth_provider_oauth_id",
        table_name="service_user_oauth",
    )

    op.drop_index(
        "ix_service_reviews_comment_id",
        table_name="service_reviews",
    )

    op.drop_index(
        "ix_service_schedule_anime_airing_at",
        table_name="service_schedule_anime",
    )

    op.drop_index(
        "ix_service_follows_user_id",
        table_name="service_follows",
    )
