from app import constants

# Digests without version use 2025 layout
SUMMARY_VERSION = 2

# Readers replayed together, keeps memory flat on busy years
BATCH_SIZE = 500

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

# Removing title from list takes its whole year out of summary
DELETE_TYPES = {
    constants.HISTORY_WATCH_DELETE: "anime",
    constants.HISTORY_READ_MANGA_DELETE: "manga",
    constants.HISTORY_READ_NOVEL_DELETE: "novel",
}

READING_TYPES = ["manga", "novel"]

PROGRESS_FIELDS = ["episodes", "volumes", "chapters"]

# Limit for top of completed titles
TOP_LIMIT = 3

# Lower scores never reach top, unscored titles fill empty places
TOP_MIN_SCORE = 7

# Why title is in top
TOP_SCORE = "score"
TOP_FAVOURITE = "favourite"
TOP_HOURS = "hours"

# Limit genres stats to 6
TOP_GENRES_LIMIT = 6

# Limit of titles displayed per month
MONTHLY_DISPLAY_LIMIT = 20

# Min genre titles count in show in stats
MIN_GENRE_OCCURENCES = 3

# Shortest run of active days counted as binge
MIN_BINGE_DAYS = 3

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

COMPLETED = "completed"
PLANNED = "planned"
DROPPED = "dropped"

# List of anime watch statuses we build stats for
TRACKED_STATUSES = [
    COMPLETED,
    PLANNED,
    DROPPED,
]
