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

    try:
        parsed = urlparse(url)
    except ValueError:
        return None

    if parsed.scheme not in ["http", "https"]:
        return None

    parts = parsed.path.strip("/").split("/")
    video_id = None

    if parsed.hostname == YOUTUBE_SHORT_HOST:
        video_id = parts[0]

    # Hosts are compared as a whole: youtube.com.example.com is not YouTube
    elif parsed.hostname in YOUTUBE_HOSTS:
        if parts[0] == "watch":
            values = parse_qs(parsed.query).get("v", [])

            if len(values) > 0:
                video_id = values[0]

        elif parts[0] in ["shorts", "embed", "live"] and len(parts) > 1:
            video_id = parts[1]

    if video_id is None:
        return None

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return None

    return video_id


def get_youtube_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"
