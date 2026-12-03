# Misc
ALCHEMY_CHUNK_LIMIT = 5000
ALCHEMY_CHUNK_LIMIT_ALT = 1000

# Bigger than any real list but keeps import requests bounded
IMPORT_MAX_ENTRIES = 30000

# Email types
EMAIL_ACTIVATION = "activation"
EMAIL_PASSWORD_RESET = "password_reset"

# Providers which deliver "name+label@domain" to "name@domain"
EMAIL_PLUS_DOMAINS = [
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "ymail.com",
    "rocketmail.com",
    "protonmail.com",
    "protonmail.ch",
    "proton.me",
    "pm.me",
    "icloud.com",
    "me.com",
    "mac.com",
]

# Gmail ignores dots and googlemail.com is the same mailbox
EMAIL_GMAIL_DOMAINS = ["gmail.com", "googlemail.com"]

# CDN endpoing
CDN_ENDPOINT = "https://cdn.hikka.io"

# Username lenght is 5-64 characters, it can contain digits as well as
# underscores (but can't start with them)
USERNAME_PATTERN = "^[A-Za-z0-9][A-Za-z0-9_]{4,63}$"

# TODO: Consider merging watch and read statuses
# Read stuff
READ_COMPLETED = "completed"
READ_READING = "reading"
READ_ON_HOLD = "on_hold"
READ_DROPPED = "dropped"
READ_PLANNED = "planned"

# Watch list statuses
WATCH_PLANNED = "planned"
WATCH_WATCHING = "watching"
WATCH_COMPLETED = "completed"
WATCH_ON_HOLD = "on_hold"
WATCH_DROPPED = "dropped"

WATCH = [
    WATCH_PLANNED,
    WATCH_WATCHING,
    WATCH_COMPLETED,
    WATCH_ON_HOLD,
    WATCH_DROPPED,
]

# Seasons
SEASON_WINTER = "winter"
SEASON_SPRING = "spring"
SEASON_SUMMER = "summer"
SEASON_FALL = "fall"

RELEASE_STATUS_DISCONTINUED = "discontinued"
RELEASE_STATUS_ANNOUNCED = "announced"
RELEASE_STATUS_FINISHED = "finished"
RELEASE_STATUS_ONGOING = "ongoing"
RELEASE_STATUS_PAUSED = "paused"

MEDIA_TYPE_SPECIAL = "special"
MEDIA_TYPE_MOVIE = "movie"
MEDIA_TYPE_MUSIC = "music"
MEDIA_TYPE_OVA = "ova"
MEDIA_TYPE_ONA = "ona"
MEDIA_TYPE_TV = "tv"

MEDIA_TYPE_LIGHT_NOVEL = "light_novel"
MEDIA_TYPE_NOVEL = "novel"

MEDIA_TYPE_ONE_SHOT = "one_shot"
MEDIA_TYPE_DOUJIN = "doujin"
MEDIA_TYPE_MANHUA = "manhua"
MEDIA_TYPE_MANHWA = "manhwa"
MEDIA_TYPE_MANGA = "manga"

AGE_RATING_R_PLUS = "r_plus"
AGE_RATING_PG_13 = "pg_13"
AGE_RATING_PG = "pg"
AGE_RATING_RX = "rx"
AGE_RATING_G = "g"
AGE_RATING_R = "r"

VIDEO_PROMO = "video_promo"
VIDEO_MUSIC = "video_music"

OST_OPENING = "opening"
OST_ENDING = "ending"

SOURCE_DIGITAL_MANGA = "digital_manga"
SOURCE_PICTURE_BOOK = "picture_book"
SOURCE_VISUAL_NOVEL = "visual_novel"
SOURCE_4_KOMA_MANGA = "4_koma_manga"
SOURCE_LIGHT_NOVEL = "light_novel"
SOURCE_CARD_GAME = "card_game"
SOURCE_WEB_MANGA = "web_manga"
SOURCE_ORIGINAL = "original"
SOURCE_MANGA = "manga"
SOURCE_MUSIC = "music"
SOURCE_NOVEL = "novel"
SOURCE_OTHER = "other"
SOURCE_RADIO = "radio"
SOURCE_GAME = "game"
SOURCE_BOOK = "book"

EXTERNAL_GENERAL = "general"
EXTERNAL_WATCH = "watch"
EXTERNAL_READ = "read"

# Franchise relations
RELATION_ALTERNATIVE_SETTING = "alternative_setting"
RELATION_ALTERNATIVE_VERSION = "alternative_version"
RELATION_PARENT_STORY = "parent_story"
RELATION_FULL_STORY = "full_story"
RELATION_SIDE_STORY = "side_story"
RELATION_ADAPTATION = "adaptation"
RELATION_SPIN_OFF = "spin_off"
RELATION_SUMMARY = "summary"
RELATION_PREQUEL = "prequel"
RELATION_SEQUEL = "sequel"

SEARCH_RESULT_SIZE = 15

# Meilisearch default maxTotalHits, it won't return more hits than that
SEARCH_MAX_HITS = 1000

MAX_USER_CLIENTS = 10

MAX_CLIENT_NAME_LENGTH = 128
MAX_CLIENT_DESCRIPTION_LENGTH = 512
MAX_CLIENT_ENDPOINT_LENGTH = 128

# Frontend redirects user to client endpoint after authorization
# so schemes which browser would execute or open locally are forbidden
FORBIDDEN_CLIENT_ENDPOINT_SCHEMES = [
    "javascript",
    "vbscript",
    "data",
    "file",
    "blob",
]

# Meilisearch index names
SEARCH_INDEX_CHARACTERS = "content_characters"
SEARCH_INDEX_COMPANIES = "content_companies"
SEARCH_INDEX_PEOPLE = "content_people"  # NOTE: rename it to person (?)
SEARCH_INDEX_ANIME = "content_anime"
SEARCH_INDEX_MANGA = "content_manga"
SEARCH_INDEX_NOVEL = "content_novel"
SEARCH_INDEX_USERS = "content_users"
SEARCH_INDEX_ARTICLES = "content_articles"

COMPANY_ANIME_PRODUCER = "producer"
COMPANY_ANIME_STUDIO = "studio"

EDIT_PENDING = "pending"
EDIT_ACCEPTED = "accepted"
EDIT_DENIED = "denied"
EDIT_CLOSED = "closed"

# Statuses for changes in the character edits
DIFF_UNCHANGED = "unchanged"
DIFF_CHANGED = "changed"
DIFF_REMOVED = "removed"
DIFF_ADDED = "added"

# Length of the text in the article without formatting
MAX_ARTICLE_LENGTH = 65536
# Limiting length of the links, just in case of abuse of query parameters
MAX_LINK_LENGTH = 256

# Validation of character extended information fields
MAX_CHARACTER_RELATIONS = 20
MAX_CHARACTER_EXTERNAL_MEDIA = 20
MAX_CHARACTER_DETAILS = 50
MAX_CHARACTER_DETAIL_VALUES = 20
MAX_CHARACTER_IMAGES = 20
MAX_CHARACTER_EXTERNAL_LINKS = 20

# Fields which are stored directly in the character
CHARACTER_BASE_FIELDS = [
    "description_ua",
    "spoiler_names",
    "synonyms",
    "name_ja",
    "name_en",
    "name_ua",
]

# Fields that requires json parsing or sql joins to validate
CHARACTER_SHEET_FIELDS = [
    "article",
    "details",
    "external",
    "media",
    "relations",
]

# Special stub for feed filter since some articles may not have any content
NO_CONTENT = "no_content"

CONTENT_ANIME = "anime"
CONTENT_MANGA = "manga"
CONTENT_NOVEL = "novel"
CONTENT_CHARACTER = "character"
CONTENT_COMPANY = "company"
CONTENT_EPISODE = "episode"
CONTENT_GENRE = "genre"
CONTENT_PERSON = "person"
CONTENT_STAFF = "staff"
CONTENT_SYSTEM_EDIT = "edit"
CONTENT_COLLECTION = "collection"
CONTENT_COMMENT = "comment"
CONTENT_ARTICLE = "article"
CONTENT_REVIEW = "review"

# Client access scopes
SCOPE_READ_USER_DETAILS = "read:user-details"
SCOPE_UPDATE_USER_EMAIL = "update:user-details:email"
SCOPE_DELETE_USER_IMAGE = "delete:user-details:image"
SCOPE_DELETE_USER_COVER = "delete:user-details:cover"
SCOPE_UPDATE_USER_USERNAME = "update:user-details:username"
SCOPE_UPDATE_USER_PASSWORD = "update:user-details:password"
SCOPE_UPDATE_USER_DESCRIPTION = "update:user-details:description"
SCOPE_UPDATE_USER_LINKS = "update:user-details:links"
SCOPE_UPDATE_USER_CUSTOMIZATION = "update:user-details:customization"
SCOPE_UPDATE_USER_NOTIFICATIONS = "update:user-details:notifications"
SCOPE_UPDATE_USER_DIGESTS = "update:user-details:digests"

SCOPE_READ_WATCHLIST = "read:watchlist"
SCOPE_UPDATE_WATCHLIST = "update:watchlist"

SCOPE_READ_READLIST = "read:readlist"
SCOPE_UPDATE_READLIST = "update:readlist"

SCOPE_EXPORT_LIST = "read:export-list"

SCOPE_READ_CLIENT_LIST = "read:client:list"
SCOPE_CREATE_CLIENT = "create:client"
SCOPE_DELETE_CLIENT = "delete:client"
SCOPE_UPDATE_CLIENT = "update:client"
SCOPE_VERIFY_CLIENT = "verify:client"
SCOPE_READ_CLIENT = "read:client"

SCOPE_READ_COLLECTIONS = "read:collection"
SCOPE_CREATE_COLLECTION = "create:collection"
SCOPE_UPDATE_COLLECTION = "update:collection"
SCOPE_DELETE_COLLECTION = "delete:collection"

SCOPE_CREATE_ARTICLE = "create:article"
SCOPE_UPDATE_ARTICLE = "update:article"
SCOPE_DELETE_ARTICLE = "delete:article"
SCOPE_READ_ARTICLES = "read:articles"
SCOPE_READ_ARTICLES_TOP = "read:articles_top"

SCOPE_READ_COMMENT_SCORE = "read:comment:score"
SCOPE_CREATE_COMMENT = "create:comment"
SCOPE_UPDATE_COMMENT = "update:comment"
SCOPE_DELETE_COMMENT = "delete:comment"

SCOPE_CREATE_REVIEW = "create:review"
SCOPE_UPDATE_REVIEW = "update:review"
SCOPE_DELETE_REVIEW = "delete:review"

SCOPE_CREATE_EDIT = "create:edit"
SCOPE_UPDATE_EDIT = "update:edit"
SCOPE_CLOSE_EDIT = "close:edit"
SCOPE_ACCEPT_EDIT = "accept:edit"
SCOPE_DENY_EDIT = "deny:edit"

SCOPE_READ_FAVOURITE = "read:favourite"
SCOPE_CREATE_FAVOURITE = "create:favourite"
SCOPE_DELETE_FAVOURITE = "delete:favourite"
SCOPE_READ_FAVOURITE_LIST = "read:favourite:list"

SCOPE_READ_FOLLOW = "read:follow"
SCOPE_FOLLOW = "follow"
SCOPE_UNFOLLOW = "unfollow"

SCOPE_READ_HISTORY = "read:history"

SCOPE_READ_NOTIFICATION = "read:notification"
SCOPE_SEEN_NOTIFICATION = "seen:notification"

SCOPE_READ_VOTE = "read:vote"
SCOPE_SET_VOTE = "set:vote"

SCOPE_READ_FEED = "read:feed"

SCOPE_UPLOAD = "upload"

ALL_SCOPES = [
    SCOPE_READ_USER_DETAILS,
    # TODO: bring back once we check current password
    # SCOPE_UPDATE_USER_EMAIL,
    SCOPE_DELETE_USER_IMAGE,
    SCOPE_DELETE_USER_COVER,
    # SCOPE_UPDATE_USER_PASSWORD,
    SCOPE_UPDATE_USER_USERNAME,
    SCOPE_UPDATE_USER_DESCRIPTION,
    SCOPE_UPDATE_USER_LINKS,
    SCOPE_UPDATE_USER_CUSTOMIZATION,
    SCOPE_UPDATE_USER_NOTIFICATIONS,
    SCOPE_UPDATE_USER_DIGESTS,
    SCOPE_READ_WATCHLIST,
    SCOPE_UPDATE_WATCHLIST,
    SCOPE_READ_READLIST,
    SCOPE_UPDATE_READLIST,
    SCOPE_EXPORT_LIST,
    SCOPE_READ_CLIENT_LIST,
    SCOPE_CREATE_CLIENT,
    SCOPE_READ_CLIENT,
    SCOPE_UPDATE_CLIENT,
    SCOPE_VERIFY_CLIENT,
    SCOPE_DELETE_CLIENT,
    SCOPE_READ_COLLECTIONS,
    SCOPE_CREATE_COLLECTION,
    SCOPE_UPDATE_COLLECTION,
    SCOPE_DELETE_COLLECTION,
    SCOPE_CREATE_ARTICLE,
    SCOPE_UPDATE_ARTICLE,
    SCOPE_DELETE_ARTICLE,
    SCOPE_READ_ARTICLES,
    SCOPE_READ_ARTICLES_TOP,
    SCOPE_READ_COMMENT_SCORE,
    SCOPE_CREATE_COMMENT,
    SCOPE_DELETE_COMMENT,
    SCOPE_UPDATE_COMMENT,
    SCOPE_CREATE_EDIT,
    SCOPE_UPDATE_EDIT,
    SCOPE_CLOSE_EDIT,
    SCOPE_ACCEPT_EDIT,
    SCOPE_DENY_EDIT,
    SCOPE_READ_FAVOURITE,
    SCOPE_CREATE_FAVOURITE,
    SCOPE_DELETE_FAVOURITE,
    SCOPE_READ_FAVOURITE_LIST,
    SCOPE_READ_FOLLOW,
    SCOPE_FOLLOW,
    SCOPE_UNFOLLOW,
    SCOPE_READ_HISTORY,
    SCOPE_READ_NOTIFICATION,
    SCOPE_SEEN_NOTIFICATION,
    SCOPE_SET_VOTE,
    SCOPE_READ_VOTE,
    SCOPE_READ_FEED,
    SCOPE_UPLOAD,
    SCOPE_CREATE_ARTICLE,
    SCOPE_UPDATE_ARTICLE,
]

# Not real scopes - will be replaced with simple versions on each scope check
SCOPE_UPDATE_USER_DETAILS = "update:user-details"
SCOPE_USER_DETAILS = "user-details"
SCOPE_WATCHLIST = "watchlist"
SCOPE_READLIST = "readlist"
SCOPE_EXPORT = "export"
SCOPE_CLIENT = "client"
SCOPE_COLLECTION = "collection"
SCOPE_ARTICLE = "article"
SCOPE_COMMENT = "comment"
SCOPE_EDIT = "edit"
SCOPE_FAVOURITE = "favourite"
SCOPE_FOLLOW_FULL = "follow-full"
SCOPE_NOTIFICATION = "notification"
SCOPE_VOTE = "vote"
SCOPE_FEED = "feed"
SCOPE_ALL = "all"

# This scope groups will be resolved at token scope checking
SCOPE_GROUPS = {
    SCOPE_UPDATE_USER_DETAILS: [
        # TODO: bring back once we check current password
        # SCOPE_UPDATE_USER_EMAIL,
        # SCOPE_UPDATE_USER_PASSWORD,
        SCOPE_UPDATE_USER_USERNAME,
        SCOPE_UPDATE_USER_DESCRIPTION,
        SCOPE_UPDATE_USER_LINKS,
        SCOPE_UPDATE_USER_CUSTOMIZATION,
        SCOPE_UPDATE_USER_NOTIFICATIONS,
        SCOPE_UPDATE_USER_DIGESTS,
        SCOPE_DELETE_USER_IMAGE,
        SCOPE_DELETE_USER_COVER,
    ],
    SCOPE_USER_DETAILS: [SCOPE_READ_USER_DETAILS, SCOPE_UPDATE_USER_DETAILS],
    SCOPE_WATCHLIST: [
        SCOPE_READ_WATCHLIST,
        SCOPE_UPDATE_WATCHLIST,
    ],
    SCOPE_READLIST: [SCOPE_READ_READLIST, SCOPE_UPDATE_READLIST],
    SCOPE_EXPORT: [SCOPE_EXPORT_LIST],
    SCOPE_CLIENT: [
        SCOPE_READ_CLIENT_LIST,
        SCOPE_CREATE_CLIENT,
        SCOPE_READ_CLIENT,
        SCOPE_UPDATE_CLIENT,
        SCOPE_VERIFY_CLIENT,
        SCOPE_DELETE_CLIENT,
    ],
    SCOPE_COLLECTION: [
        SCOPE_CREATE_COLLECTION,
        SCOPE_READ_COLLECTIONS,
        SCOPE_UPDATE_COLLECTION,
        SCOPE_DELETE_COLLECTION,
    ],
    SCOPE_ARTICLE: [
        SCOPE_CREATE_ARTICLE,
        SCOPE_UPDATE_ARTICLE,
        SCOPE_DELETE_ARTICLE,
        SCOPE_READ_ARTICLES,
        SCOPE_READ_ARTICLES_TOP,
    ],
    SCOPE_COMMENT: [
        SCOPE_READ_COMMENT_SCORE,
        SCOPE_UPDATE_COMMENT,
        SCOPE_DELETE_COMMENT,
        SCOPE_CREATE_COMMENT,
    ],
    SCOPE_EDIT: [
        SCOPE_CREATE_EDIT,
        SCOPE_UPDATE_EDIT,
        SCOPE_CLOSE_EDIT,
        SCOPE_ACCEPT_EDIT,
        SCOPE_DENY_EDIT,
    ],
    SCOPE_FAVOURITE: [
        SCOPE_READ_FAVOURITE,
        SCOPE_CREATE_FAVOURITE,
        SCOPE_DELETE_FAVOURITE,
        SCOPE_READ_FAVOURITE_LIST,
    ],
    SCOPE_FOLLOW_FULL: [
        SCOPE_READ_FOLLOW,
        SCOPE_FOLLOW,
        SCOPE_UNFOLLOW,
    ],
    SCOPE_NOTIFICATION: [SCOPE_READ_NOTIFICATION, SCOPE_SEEN_NOTIFICATION],
    SCOPE_VOTE: [
        SCOPE_READ_VOTE,
        SCOPE_SET_VOTE,
    ],
    SCOPE_FEED: [SCOPE_READ_FEED],
    SCOPE_ALL: ALL_SCOPES,
}

# Roles
# TODO: move to separate file (?)
ROLE_USER = "user"
ROLE_MODERATOR = "moderator"
ROLE_ADMIN = "admin"
ROLE_NOT_ACTIVATED = "not_activated"
ROLE_DELETED = "deleted"

# Permissions
PERMISSION_EDIT_CREATE = "edit:create"
PERMISSION_EDIT_ACCEPT = "edit:accept"
PERMISSION_EDIT_REJECT = "edit:reject"
PERMISSION_EDIT_UPDATE = "edit:update"
PERMISSION_EDIT_UPDATE_MODERATOR = "edit:update_moderator"
PERMISSION_EDIT_CLOSE = "edit:close"
PERMISSION_EDIT_AUTO = "edit:auto"
PERMISSION_UPLOAD_AVATAR = "upload:avatar"
PERMISSION_UPLOAD_COVER = "upload:cover"
PERMISSION_UPLOAD_ATTACHMENT = "upload:attachment"
PERMISSION_COMMENT_WRITE = "comment:write"
PERMISSION_COMMENT_EDIT = "comment:edit"
PERMISSION_COMMENT_HIDE = "comment:hide"
PERMISSION_COMMENT_HIDE_ADMIN = "comment:hide_admin"
PERMISSION_REVIEW_WRITE = "review:write"
PERMISSION_REVIEW_EDIT = "review:edit"
PERMISSION_REVIEW_DELETE = "review:delete"
PERMISSION_COLLECTION_CREATE = "collection:create"
PERMISSION_COLLECTION_UPDATE = "collection:update"
PERMISSION_COLLECTION_DELETE = "collection:delete"
PERMISSION_COLLECTION_UPDATE_MODERATOR = "collection:update_moderator"
PERMISSION_COLLECTION_DELETE_MODERATOR = "collection:delete_moderator"
PERMISSION_VOTE_SET = "vote:set"
PERMISSION_CLIENT_CREATE = "client:create"
PERMISSION_CLIENT_UPDATE = "client:update"
PERMISSION_CLIENT_DELETE = "client:delete"
PERMISSION_CLIENT_VERIFY = "client:verify"
PERMISSION_CLIENT_DELETE_ADMIN = "client:delete_admin"

PERMISSION_ARTICLE_CREATE = "article:create"
PERMISSION_ARTICLE_UPDATE = "article:update"
PERMISSION_ARTICLE_DELETE = "article:delete"
PERMISSION_ARTICLE_UPDATE_MODERATOR = "article:update_moderator"
PERMISSION_ARTICLE_DELETE_MODERATOR = "article:delete_moderator"
PERMISSION_ARTICLE_TRUSTED = "article:trusted"

PERMISSION_CLIENT_LIST_ALL = "client:list_all"

PERMISSION_ADMIN_UPDATE_USER = "admin:user:update"

# Permissions for managing a certain categories of articles
PERMISSION_ARTICLE_CATEGORY_NEWS = "article:category:news"
PERMISSION_ARTICLE_CATEGORY_SYSTEM = "article:category:system"
PERMISSION_ARTICLE_CATEGORY_REVIEWS = "article:category:reviews"
PERMISSION_ARTICLE_CATEGORY_ORIGINAL = "article:category:original"

NOT_ACTIVATED_PERMISSIONS = [
    PERMISSION_UPLOAD_AVATAR,
    PERMISSION_UPLOAD_COVER,
]

USER_PERMISSIONS = [
    *NOT_ACTIVATED_PERMISSIONS,
    PERMISSION_ARTICLE_CATEGORY_NEWS,
    PERMISSION_ARTICLE_CATEGORY_REVIEWS,
    PERMISSION_ARTICLE_CATEGORY_ORIGINAL,
    PERMISSION_EDIT_CREATE,
    PERMISSION_EDIT_UPDATE,
    PERMISSION_EDIT_CLOSE,
    PERMISSION_COMMENT_WRITE,
    PERMISSION_COMMENT_EDIT,
    PERMISSION_COMMENT_HIDE,
    PERMISSION_REVIEW_WRITE,
    PERMISSION_REVIEW_EDIT,
    PERMISSION_REVIEW_DELETE,
    PERMISSION_VOTE_SET,
    PERMISSION_COLLECTION_CREATE,
    PERMISSION_COLLECTION_UPDATE,
    PERMISSION_COLLECTION_DELETE,
    PERMISSION_CLIENT_CREATE,
    PERMISSION_CLIENT_UPDATE,
    PERMISSION_CLIENT_DELETE,
    PERMISSION_ARTICLE_CREATE,
    PERMISSION_ARTICLE_UPDATE,
    PERMISSION_ARTICLE_DELETE,
    PERMISSION_UPLOAD_ATTACHMENT,
]

MODERATOR_PERMISSIONS = [
    *USER_PERMISSIONS,
    PERMISSION_EDIT_ACCEPT,
    PERMISSION_EDIT_REJECT,
    PERMISSION_EDIT_AUTO,
    PERMISSION_EDIT_UPDATE_MODERATOR,
]

ADMIN_PERMISSIONS = [
    *MODERATOR_PERMISSIONS,
    PERMISSION_CLIENT_DELETE_ADMIN,
    PERMISSION_ADMIN_UPDATE_USER,
    PERMISSION_ARTICLE_CATEGORY_SYSTEM,
    # Moved permissions from moderators
    # TODO: do review
    PERMISSION_COMMENT_HIDE_ADMIN,
    PERMISSION_COLLECTION_UPDATE_MODERATOR,
    PERMISSION_COLLECTION_DELETE_MODERATOR,
    PERMISSION_CLIENT_VERIFY,
    PERMISSION_ARTICLE_UPDATE_MODERATOR,
    PERMISSION_ARTICLE_DELETE_MODERATOR,
    PERMISSION_ARTICLE_TRUSTED,
    PERMISSION_CLIENT_LIST_ALL,
]

ALL_PERMISSIONS = ADMIN_PERMISSIONS

# Role permissions
ROLES = {
    ROLE_USER: USER_PERMISSIONS,
    ROLE_MODERATOR: MODERATOR_PERMISSIONS,
    ROLE_ADMIN: ADMIN_PERMISSIONS,
    ROLE_NOT_ACTIVATED: NOT_ACTIVATED_PERMISSIONS,
    ROLE_DELETED: [],
}

# Upload types
UPLOAD_AVATAR = "avatar"
UPLOAD_COVER = "cover"
UPLOAD_ATTACHMENT = "attachment"
UPLOAD_CHARACTER_IMAGE = "character_image"

# Media types, everything except images is stored outside of our servers
MEDIA_YOUTUBE = "youtube"
MEDIA_IMAGE = "image"

# Todo types
TODO_SYNOPSIS_UA = "synopsis_ua"
TODO_TITLE_UA = "title_ua"

# Log types
LOG_FAVOURITE = "favourite_add"
LOG_FAVOURITE_REMOVE = "favourite_remove"
LOG_COMMENT_WRITE = "comment_write"
LOG_COMMENT_EDIT = "comment_edit"
LOG_COMMENT_HIDE = "comment_hide"
LOG_FOLLOW = "follow"
LOG_UNFOLLOW = "unfollow"
LOG_UPLOAD = "upload"
LOG_SIGNUP = "signup"
LOG_LOGIN = "login"
LOG_LOGIN_OAUTH = "login_oauth"
LOG_LOGIN_THIRDPARTY = "login_thirdparty"
LOG_ACTIVATION = "activation"
LOG_ACTIVATION_RESEND = "activation_resend"
LOG_PASSWORD_RESET = "password_reset"
LOG_PASSWORD_RESET_CONFIRM = "password_reset_confirm"
LOG_EDIT_CREATE = "edit_create"
LOG_EDIT_UPDATE = "edit_update"
LOG_EDIT_CLOSE = "edit_close"
LOG_EDIT_ACCEPT = "edit_accept"
LOG_EDIT_ACCEPT_AUTO = "edit_accept_auto"
LOG_EDIT_UPDATE_ACCEPT_AUTO = "edit_update_accept_auto"
LOG_EDIT_DENY = "edit_deny"
LOG_WATCH_CREATE = "watch_create"
LOG_WATCH_UPDATE = "watch_update"
LOG_WATCH_DELETE = "watch_delete"
LOG_READ_CREATE = "read_create"
LOG_READ_UPDATE = "read_update"
LOG_READ_DELETE = "read_delete"
LOG_SETTINGS_LINKS = "settings_links"
LOG_SETTINGS_DESCRIPTION = "settings_description"
LOG_SETTINGS_CUSTOMIZATION = "settings_customization"
LOG_SETTINGS_IMAGE_DELETE = "settings_image_delete"
LOG_SETTINGS_WATCH_DELETE = "settings_watch_delete"
LOG_SETTINGS_READ_DELETE = "settings_read_delete"
LOG_SETTINGS_USERNAME = "settings_username"
LOG_SETTINGS_IGNORED_NOTIFICATIONS = "settings_ignored_notifications"
LOG_SETTINGS_EMAIL = "settings_email"
LOG_SETTINGS_PASSWORD = "settings_password"
LOG_SETTINGS_IMPORT_WATCH = "settings_import_watch"
LOG_SETTINGS_IMPORT_READ = "settings_import_read"
LOG_COLLECTION_CREATE = "collection_create"
LOG_COLLECTION_UPDATE = "collection_update"
LOG_COLLECTION_DELETE = "collection_delete"
LOG_VOTE_SET = "vote_set"
LOG_SCHEDULE_ANIME = "schedule_anime"
LOG_SCHEDULE_ANIME_ROLLBACK = "schedule_anime_rollback"
LOG_CONTENT_DELETED = "content_deleted"
LOG_ARTICLE_CREATE = "article_create"
LOG_ARTICLE_UPDATE = "article_update"
LOG_ARTICLE_DELETE = "article_delete"
LOG_ARTIFACT_PRIVACY = "artifact_privacy"

# History types
HISTORY_WATCH = "watch"
HISTORY_READ_MANGA = "read_manga"
HISTORY_READ_NOVEL = "read_novel"
HISTORY_WATCH_DELETE = "watch_delete"
HISTORY_READ_MANGA_DELETE = "read_manga_delete"
HISTORY_READ_NOVEL_DELETE = "read_novel_delete"
HISTORY_FAVOURITE_ANIME = "favourite_anime_add"
HISTORY_FAVOURITE_MANGA = "favourite_manga_add"
HISTORY_FAVOURITE_NOVEL = "favourite_novel_add"
HISTORY_FAVOURITE_ANIME_REMOVE = "favourite_anime_remove"
HISTORY_FAVOURITE_MANGA_REMOVE = "favourite_manga_remove"
HISTORY_FAVOURITE_NOVEL_REMOVE = "favourite_novel_remove"
HISTORY_WATCH_IMPORT = "watch_import"
HISTORY_READ_IMPORT = "read_import"

# Notification types
NOTIFICATION_COMMENT_REPLY = "comment_reply"
NOTIFICATION_COMMENT_VOTE = "comment_vote"
NOTIFICATION_COMMENT_TAG = "comment_tag"
NOTIFICATION_COLLECTION_COMMENT = "collection_comment"
NOTIFICATION_ARTICLE_COMMENT = "article_comment"
NOTIFICATION_COLLECTION_VOTE = "collection_vote"
NOTIFICATION_ARTICLE_VOTE = "article_vote"
NOTIFICATION_EDIT_COMMENT = "edit_comment"
NOTIFICATION_EDIT_ACCEPTED = "edit_accepted"
NOTIFICATION_EDIT_DENIED = "edit_denied"
NOTIFICATION_EDIT_UPDATED = "edit_updated"
NOTIFICATION_HIKKA_UPDATE = "hikka_update"
NOTIFICATION_SCHEDULE_ANIME = "schedule_anime"
NOTIFICATION_FOLLOW = "follow"
NOTIFICATION_THIRDPARTY_LOGIN = "thirdparty_login"

NOTIFICATION_TYPES = [
    NOTIFICATION_COMMENT_REPLY,
    NOTIFICATION_COMMENT_VOTE,
    NOTIFICATION_COMMENT_TAG,
    NOTIFICATION_COLLECTION_COMMENT,
    NOTIFICATION_ARTICLE_COMMENT,
    NOTIFICATION_COLLECTION_VOTE,
    NOTIFICATION_ARTICLE_VOTE,
    NOTIFICATION_EDIT_COMMENT,
    NOTIFICATION_EDIT_ACCEPTED,
    NOTIFICATION_EDIT_DENIED,
    NOTIFICATION_EDIT_UPDATED,
    NOTIFICATION_HIKKA_UPDATE,
    NOTIFICATION_SCHEDULE_ANIME,
    NOTIFICATION_FOLLOW,
    NOTIFICATION_THIRDPARTY_LOGIN,
]

# Collections
COLLECTION_PUBLIC = "public"
COLLECTION_UNLISTED = "unlisted"
COLLECTION_PRIVATE = "private"

# Articles
ARTICLE_SYSTEM = "system"
ARTICLE_REVIEWS = "reviews"
ARTICLE_ORIGINAL = "original"
ARTICLE_NEWS = "news"

ARTICLE_CATEGORY_TO_PERMISSION = {
    ARTICLE_ORIGINAL: PERMISSION_ARTICLE_CATEGORY_ORIGINAL,
    ARTICLE_NEWS: PERMISSION_ARTICLE_CATEGORY_NEWS,
    ARTICLE_REVIEWS: PERMISSION_ARTICLE_CATEGORY_REVIEWS,
    ARTICLE_SYSTEM: PERMISSION_ARTICLE_CATEGORY_SYSTEM,
}

# Digests
DIGEST_ACTIVITY = "activity"
DIGEST_USER_STATS = "user_stats"

# Sync update queues
SYNC_UPDATE_COLLECTION_RANKING = "collection_ranking"
SYNC_UPDATE_USER_STATS = "user_stats"
SYNC_UPDATE_ACTIVITY = "activity"
SYNC_UPDATE_EXPORT = "export"

# Postgres advisory lock keys
ADVISORY_LOCK_SEARCH_SYNC = 1
