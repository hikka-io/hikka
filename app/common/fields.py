from pydantic import AfterValidator, BeforeValidator, Field
from app.utils import from_timestamp, utcnow
from datetime import datetime, timedelta
from typing import Annotated


Year = Annotated[int, Field(ge=1900, le=2100)]

Synonyms = Annotated[
    list[Annotated[str, Field(max_length=255)]],
    Field(max_length=100),
]

# Repeats are dropped since each slug becomes its own query filter
FilterSlugs = Annotated[
    list[str],
    Field(max_length=100),
    AfterValidator(lambda slugs: list(dict.fromkeys(slugs))),
]


def parse_timestamp(value):
    # bool is int in Python but never a timestamp
    if isinstance(value, bool):
        raise ValueError("Invalid timestamp")

    try:
        return from_timestamp(value)

    except (OverflowError, OSError):
        raise ValueError("Timestamp out of range")


def check_list_date(date: datetime) -> datetime:
    if date.year < 1900:
        raise ValueError("Date is too far in the past")

    # A week of slack covers time zones and planned starts
    if date > utcnow() + timedelta(days=7):
        raise ValueError("Date is too far in the future")

    return date


ListDate = Annotated[
    datetime,
    BeforeValidator(parse_timestamp),
    AfterValidator(check_list_date),
]
