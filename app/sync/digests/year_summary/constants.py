from app import constants

# Digests without version use 2025 layout
SUMMARY_VERSION = 2

# Days with more minutes of watching and reading are treated as backfill
BACKFILL_DAY_LIMIT = 18 * 60

# Assumed reading time in minutes
CHAPTER_MINUTES = {"manga": 5, "novel": 10}
VOLUME_MINUTES = {"manga": 40, "novel": 240}

CONTENT_TYPES = {
    constants.HISTORY_WATCH: "anime",
    constants.HISTORY_READ_MANGA: "manga",
    constants.HISTORY_READ_NOVEL: "novel",
}

# Limit for top of completed titles
TOP_LIMIT = 3

# Limit genres stats to 6
TOP_GENRES_LIMIT = 6

# Limit of titles displayed per month
MONTHLY_DISPLAY_LIMIT = 20

# Min genre titles count in show in stats
MIN_GENRE_OCCURENCES = 3

# List of months because why not
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]


DEFAULT_WATCH_ENTRY = {
    "complete_time": None,
    "total_episodes": 0,
    "new_watch": False,
    "watch_count": 0,
    "rewatches": 0,
    "status": None,
    "score": None,
    "title_score": None,
    "title_scored_by": None,
    "content": None,
}

DEFAULT_READ_ENTRY = {
    "complete_time": None,
    "total_chapters": 0,
    "total_volumes": 0,
    "new_read": False,
    "read_count": 0,
    "rereads": 0,
    "status": None,
    "score": None,
    "title_score": None,
    "title_scored_by": None,
    "content": None,
}

COMPLETED = "completed"
PLANNED = "planned"
DROPPED = "dropped"

# List of anime watch statuses we build stats for
TRACKED_STATUSES = [
    COMPLETED,
    PLANNED,
    DROPPED,
]
