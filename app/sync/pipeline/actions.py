from app.sync.reviews import refresh_review_scores, update_review_score
from app.sync.ranking.collections import queue_collection_ranking
from app.sync.digests.user_stats import queue_user_stats
from app.sync.favourites import update_favourites_count
from app.sync.digests.activity import queue_activity
from app.sync.export import queue_export
from app.database import sessionmanager
from .runner import process_logs
from app import constants

from app.sync.notifications.generate import (
    generate_thirdparty_login,
    generate_collection_vote,
    generate_anime_schedule,
    generate_comment_write,
    generate_article_vote,
    generate_comment_vote,
    generate_edit_update,
    generate_edit_accept,
    generate_edit_deny,
    generate_follow,
)

from app.sync.history.generate import (
    generate_favourite_delete,
    generate_watch_delete,
    generate_import_watch,
    generate_import_read,
    generate_read_delete,
    generate_favourite,
    generate_watch,
    generate_read,
)


actions = {
    constants.LOG_WATCH_CREATE: [
        generate_watch,
        update_review_score,
        queue_export,
        queue_activity,
    ],
    constants.LOG_WATCH_UPDATE: [
        generate_watch,
        update_review_score,
        queue_export,
        queue_activity,
    ],
    constants.LOG_WATCH_DELETE: [
        generate_watch_delete,
        update_review_score,
        queue_export,
    ],
    constants.LOG_READ_CREATE: [
        generate_read,
        update_review_score,
        queue_export,
        queue_activity,
    ],
    constants.LOG_READ_UPDATE: [
        generate_read,
        update_review_score,
        queue_export,
        queue_activity,
    ],
    constants.LOG_READ_DELETE: [
        generate_read_delete,
        update_review_score,
        queue_export,
    ],
    constants.LOG_SETTINGS_IMPORT_WATCH: [
        generate_import_watch,
        refresh_review_scores,
        queue_export,
    ],
    constants.LOG_SETTINGS_IMPORT_READ: [
        generate_import_read,
        refresh_review_scores,
        queue_export,
    ],
    constants.LOG_SETTINGS_WATCH_DELETE: [
        refresh_review_scores,
        queue_export,
    ],
    constants.LOG_SETTINGS_READ_DELETE: [
        refresh_review_scores,
        queue_export,
    ],
    constants.LOG_FAVOURITE: [
        generate_favourite,
        update_favourites_count,
        queue_collection_ranking,
        queue_user_stats,
        queue_activity,
    ],
    constants.LOG_FAVOURITE_REMOVE: [
        generate_favourite_delete,
        update_favourites_count,
        queue_collection_ranking,
        queue_user_stats,
    ],
    constants.LOG_COMMENT_WRITE: [
        generate_comment_write,
        queue_collection_ranking,
        queue_user_stats,
        queue_activity,
    ],
    constants.LOG_COMMENT_HIDE: [
        queue_collection_ranking,
        queue_user_stats,
    ],
    constants.LOG_COMMENT_EDIT: [
        queue_user_stats,
    ],
    constants.LOG_VOTE_SET: [
        generate_comment_vote,
        generate_collection_vote,
        generate_article_vote,
        queue_collection_ranking,
    ],
    constants.LOG_FOLLOW: [
        generate_follow,
        queue_activity,
    ],
    constants.LOG_EDIT_CREATE: [
        queue_user_stats,
        queue_activity,
    ],
    constants.LOG_EDIT_ACCEPT_AUTO: [
        queue_user_stats,
        queue_activity,
    ],
    constants.LOG_EDIT_UPDATE: [
        generate_edit_update,
    ],
    constants.LOG_EDIT_ACCEPT: [
        generate_edit_accept,
    ],
    constants.LOG_EDIT_DENY: [
        generate_edit_deny,
    ],
    constants.LOG_SCHEDULE_ANIME: [
        generate_anime_schedule,
    ],
    constants.LOG_LOGIN_THIRDPARTY: [
        generate_thirdparty_login,
    ],
    constants.LOG_COLLECTION_CREATE: [
        queue_activity,
    ],
    constants.LOG_ARTICLE_CREATE: [
        queue_activity,
    ],
}


async def update_pipeline():
    """Run actions for new logs"""

    async with sessionmanager.session() as session:
        await process_logs(session, actions)
