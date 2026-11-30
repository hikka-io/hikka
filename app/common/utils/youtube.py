from urllib.parse import parse_qs, urlparse
import re


YOUTUBE_SHORT_HOST = "youtu.be"

YOUTUBE_HOSTS = [
    "music.youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtube.com",
]


def get_youtube_id(url: str) -> str | None:
    """Return id of the video or nothing if it's not a link to the video"""

    video_id = find_youtube_id(url)

    if video_id is None:
        return None

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return None

    return video_id


def find_youtube_id(url: str) -> str | None:
    try:
        parsed = urlparse(url)
    except ValueError:
        return None

    if parsed.scheme not in ["http", "https"]:
        return None

    parts = parsed.path.strip("/").split("/")

    if parsed.hostname == YOUTUBE_SHORT_HOST:
        return parts[0]

    # Hosts are compared as a whole: youtube.com.example.com is not YouTube
    if parsed.hostname not in YOUTUBE_HOSTS:
        return None

    if parts[0] == "watch":
        values = parse_qs(parsed.query).get("v", [])

        if len(values) == 0:
            return None

        return values[0]

    if parts[0] in ["shorts", "embed", "live"] and len(parts) > 1:
        return parts[1]

    return None


def get_youtube_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"
