from app import constants

# Digests without version use 2025 layout
SUMMARY_VERSION = 2

# Readers replayed together, keeps memory flat on busy years
BATCH_SIZE = 500

# Digests encoded and saved together
SAVE_BATCH_SIZE = 100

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

# Fewer Hikka votes than this fall back to aggregator score
NATIVE_SCORE_MIN_VOTES = 50

# List actions placed on weekday and hour grid
ACTIVITY_LOG_TYPES = [
    constants.LOG_WATCH_CREATE,
    constants.LOG_WATCH_UPDATE,
    constants.LOG_READ_CREATE,
    constants.LOG_READ_UPDATE,
]

# Hours from 22:00 to 04:00 in Kyiv time
NIGHT_HOURS = [22, 23, 0, 1, 2, 3]

SCORE_LOG_TYPES = [
    constants.LOG_WATCH_UPDATE,
    constants.LOG_READ_UPDATE,
]

# Strictest and most generous titles shown as cards
SCORE_CARDS_LIMIT = 3

# Biggest score changes shown, count covers the rest
CHANGED_SCORES_LIMIT = 20

# Reply partners shown, most replies first
PARTNERS_LIMIT = 3

# Accepted edit filling empty field with this suffix is translation
TRANSLATION_SUFFIX = "_ua"

# Featured edit is picked by characters changed in these fields
DESCRIPTION_FIELDS = ["synopsis_ua", "synopsis_en", "description_ua"]

# Edits with fewer characters changed are never featured
FEATURED_EDIT_MIN_CHANGED = 50

# Review verdicts in order they are shown
REVIEW_VERDICTS = ["yes", "maybe", "no"]

RECOMMENDED = "yes"

# Completed titles scored this high or more can be gems
GEM_MIN_SCORE = 8

# Share of titles completed in year with fewest lists, per content type
GEM_LIST_SHARE = 0.1

# Gems shown, count covers the rest
GEMS_LIMIT = 10

# Anime completed by most readers in year
HIKKA_TOP_LIMIT = 8

# Persona traits in order they are drawn
TRAITS = ["critic", "gems", "maker", "night", "voice", "marathon", "breadth"]

# Readers below these get no persona and are left out of titles median
PERSONA_MIN_ACTIVE_DAYS = 3
PERSONA_MIN_COMPLETED = 1

# Least data reader needs for trait to be ranked
CRITIC_MIN_TITLES = 10
MAKER_MIN_EDITS = 3
NIGHT_MIN_ACTIONS = 50
VOICE_MIN_VOTES = 10

# Breadth added for each content type past first one
BREADTH_TYPE_BONUS = 2

# Percentiles needed for persona type, suffix and badges
TYPE_MIN_PERCENTILE = 0.75
SUFFIX_MIN_PERCENTILE = 0.7
BADGE_MIN_PERCENTILE = 0.85

# Highest score in title list counted as perfect
PERFECT_SCORE = 10

# Author roles in order they are shown
AUTHOR_ROLES = ["story", "art"]

CROSSOVERS_LIMIT = 20

# Manga and novels with most chapters shown, counts cover the rest
READING_TITLES_LIMIT = 20

STUDIOS_LIMIT = 4

# Anime sources grouped into labels shown on page
SOURCE_LABELS = {
    constants.SOURCE_4_KOMA_MANGA: "manga",
    constants.SOURCE_DIGITAL_MANGA: "web_manga",
    constants.SOURCE_LIGHT_NOVEL: "light_novel",
    constants.SOURCE_WEB_MANGA: "web_manga",
    constants.SOURCE_ORIGINAL: "original",
    constants.SOURCE_MANGA: "manga",
    constants.SOURCE_NOVEL: "novel",
    constants.SOURCE_BOOK: "novel",
}

SOURCE_OTHER = "other"

FRANCHISES_LIMIT = 5

# Long franchises keep parts from user's list first
FRANCHISE_PARTS_LIMIT = 40

# Anime of these types are never counted as franchise parts
FRANCHISE_SKIP_MEDIA_TYPES = [
    constants.MEDIA_TYPE_SPECIAL,
    constants.MEDIA_TYPE_MUSIC,
]

# Franchise part completed this year, earlier, in list or not in list
PART_NEW = "n"
PART_EARLIER = "e"
PART_LISTED = "h"
PART_OUTSIDE = "o"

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
