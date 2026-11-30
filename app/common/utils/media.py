from .youtube import get_youtube_id
from app import constants


def get_media_type(url: str) -> str:
    if get_youtube_id(url) is not None:
        return constants.MEDIA_YOUTUBE

    return constants.MEDIA_IMAGE
