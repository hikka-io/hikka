from app import constants
from enum import Enum


# Enums for uploaded files and embedded media
class MediaTypeEnum(str, Enum):
    youtube = constants.MEDIA_YOUTUBE
    image = constants.MEDIA_IMAGE
