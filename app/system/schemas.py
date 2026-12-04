from app.schemas import PaginationResponse
from app.schemas import CustomModel
from app.schemas import datetime_pd
from pydantic import Field


# Args
class EventArgs(CustomModel):
    r: str | None = Field(max_length=2048)
    d: str = Field(max_length=2048)
    u: str = Field(max_length=2048)
    n: str = Field(max_length=255)


# Responses
class ImageResponse(CustomModel):
    created: datetime_pd
    path: str


class ImagesPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[ImageResponse]
