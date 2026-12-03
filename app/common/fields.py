from typing import Annotated
from pydantic import Field


Year = Annotated[int, Field(ge=1900, le=2100)]
