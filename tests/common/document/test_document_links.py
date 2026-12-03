from app.common.schemas import Document
from pydantic import ValidationError
import pytest


def create_link(url):
    return {
        "type": "p",
        "children": [
            {
                "type": "a",
                "url": url,
                "children": [{"text": "Посилання"}],
            }
        ],
    }


def create_video(url):
    return {"type": "video", "url": url, "children": [{"text": ""}]}


async def test_document_links():
    links = [
        "https://example.com/",
        "mailto:user@example.com",
        "/characters/levi-565409",
        "#history",
    ]

    for url in links:
        Document(nodes=[create_link(url)])


async def test_document_links_bad():
    links = [
        "javascript:alert(1)",
        "//example.com",
        "characters",
        "https://example.com/\n",
    ]

    for url in links:
        with pytest.raises(ValidationError):
            Document(nodes=[create_link(url)])


async def test_document_videos():
    videos = [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
    ]

    for url in videos:
        Document(nodes=[create_video(url)])


async def test_document_videos_bad():
    videos = [
        # Host only looks like YouTube
        "https://youtube.com.example.com/watch?v=dQw4w9WgXcQ",
        # Not a link to the video
        "https://www.youtube.com/",
        "https://example.com/video.mp4",
    ]

    for url in videos:
        with pytest.raises(ValidationError):
            Document(nodes=[create_video(url)])
