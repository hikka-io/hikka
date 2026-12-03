from pydantic import AfterValidator, Field
from typing import Annotated


Year = Annotated[int, Field(ge=1900, le=2100)]

# Repeats are dropped since each slug becomes its own query filter
FilterSlugs = Annotated[
    list[str],
    Field(max_length=100),
    AfterValidator(lambda slugs: list(dict.fromkeys(slugs))),
]
