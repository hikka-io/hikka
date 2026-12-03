from app.common.utils import get_youtube_url
from app.common.utils import get_media_type
from app.common.utils import get_youtube_id
from app.common.utils import is_valid_link
from app.common.utils import is_text_link
from app import constants


VIDEO_ID = "dQw4w9WgXcQ"


async def test_is_valid_link():
    # Links to the other websites
    assert is_valid_link("https://example.com/") is True
    assert is_valid_link("http://example.com/page?query=1") is True
    assert is_valid_link("HTTPS://EXAMPLE.COM/") is True

    # Everything else is not allowed
    assert is_valid_link("/characters") is False
    assert is_valid_link("ftp://example.com/") is False
    assert is_valid_link("javascript:alert(1)") is False
    assert is_valid_link("mailto:user@example.com") is False
    assert is_valid_link("https://") is False

    # Control characters may hide the real address
    assert is_valid_link("https://example.com/\n") is False
    assert is_valid_link("https://exa\x00mple.com/") is False

    # Link is too long
    long_link = "https://example.com/" + "a" * constants.MAX_LINK_LENGTH
    assert is_valid_link(long_link) is False


async def test_is_text_link():
    # Other websites
    assert is_text_link("https://example.com/") is True
    assert is_text_link("https://") is False

    # Email and phone number
    assert is_text_link("mailto:user@example.com") is True
    assert is_text_link("tel:+380000000000") is True
    assert is_text_link("mailto:") is False

    # Anchor and other page of the same website
    assert is_text_link("#history") is True
    assert is_text_link("/characters/levi-565409") is True

    # Browsers treat these as links to the other website
    assert is_text_link("//example.com") is False
    assert is_text_link("/\\example.com") is False

    # Unsafe or unknown links
    assert is_text_link("javascript:alert(1)") is False
    assert is_text_link("data:text/html,test") is False
    assert is_text_link("characters") is False
    assert is_text_link("/characters\t") is False

    long_link = "/" + "a" * constants.MAX_LINK_LENGTH
    assert is_text_link(long_link) is False


async def test_get_youtube_id():
    links = [
        f"https://www.youtube.com/watch?v={VIDEO_ID}",
        f"https://youtube.com/watch?v={VIDEO_ID}&t=10",
        f"https://m.youtube.com/watch?v={VIDEO_ID}",
        f"https://music.youtube.com/watch?v={VIDEO_ID}",
        f"https://youtu.be/{VIDEO_ID}",
        f"https://www.youtube.com/shorts/{VIDEO_ID}",
        f"https://www.youtube.com/embed/{VIDEO_ID}",
        f"https://www.youtube.com/live/{VIDEO_ID}",
        f"http://www.youtube.com/watch?v={VIDEO_ID}",
    ]

    for link in links:
        assert get_youtube_id(link) == VIDEO_ID, link


async def test_get_youtube_id_bad():
    links = [
        # Host is compared as a whole
        f"https://youtube.com.example.com/watch?v={VIDEO_ID}",
        f"https://notyoutube.com/watch?v={VIDEO_ID}",
        # Not a link to the video
        "https://www.youtube.com/",
        "https://www.youtube.com/watch",
        "https://www.youtube.com/shorts",
        "https://www.youtube.com/channel/UC0000000000",
        # Video ids are always 11 characters long
        "https://www.youtube.com/watch?v=short",
        "https://youtu.be/dQw4w9WgXcQ0",
        "https://youtu.be/dQw4w9WgX!Q",
        # Only links to the website
        f"ftp://youtube.com/watch?v={VIDEO_ID}",
        f"youtube.com/watch?v={VIDEO_ID}",
        "https://[bad",
    ]

    for link in links:
        assert get_youtube_id(link) is None, link


async def test_get_youtube_url():
    assert get_youtube_url(VIDEO_ID) == (
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )


async def test_get_media_type():
    youtube_link = f"https://youtu.be/{VIDEO_ID}"

    assert get_media_type(youtube_link) == constants.MEDIA_YOUTUBE
    assert get_media_type("https://example.com/") == constants.MEDIA_IMAGE
