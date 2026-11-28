
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)


ExceptionIdentifier = Annotated[

    str,

    StringConstraints(
        pattern=r"^[a-f0-9]{64}$",
    ),
]


RunIdentifier = Annotated[

    str,

    StringConstraints(
        pattern=r"^[a-f0-9]{32}$",
    ),
]


FilterIdentifier = Annotated[

    str,

    StringConstraints(

        strip_whitespace=True,

        min_length=1,

        max_length=256,
    ),
]


class ExceptionRunRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    allow_provisional: bool = Field(

        default=False,

        strict=True,
    )

    procurement_plan_id: str | None = None

    @field_validator("procurement_plan_id")
    @classmethod
    def validate_plan_identifier(cls, value):

        if value is None:
            return None

        try:

            return UUID(value).hex

        except (
            ValueError,
            TypeError,
            AttributeError,
        ) as error:

            raise ValueError(

                "Invalid procurement plan ID"

            ) from error


class Pagination(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    limit: int = Field(
        default=50,
        ge=1,
        le=500,
    )

    offset: int = Field(
        default=0,
        ge=0,
    )
