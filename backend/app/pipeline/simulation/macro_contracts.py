
from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class MacroShock(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        frozen=True,
    )

    shock_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    indicator: str = Field(
        min_length=1,
        max_length=128,
    )

    operation: Literal[
        "percentage",
        "absolute",
    ] = "percentage"

    magnitude: float = Field(
        ge=-1000000,
        le=1000000,
    )

    start: date
    end: date

    rationale: str = Field(
        min_length=1,
        max_length=1000,
    )

    @field_validator(
        "indicator",
        "rationale",
    )
    @classmethod
    def validate_text(cls, value):

        value = value.strip()

        if not value:
            raise ValueError(
                "Blank macro assumption field"
            )

        return value

    @field_validator("start", "end")
    @classmethod
    def month_start(cls, value):

        if value.day != 1:
            raise ValueError(
                "Macro shock dates must be month-start"
            )

        return value

    @model_validator(mode="after")
    def validate_shock(self):

        if self.start > self.end:
            raise ValueError(
                "Invalid macro shock date range"
            )

        if self.operation == "percentage":

            if not -50 <= self.magnitude <= 100:
                raise ValueError(
                    "Percentage shock outside bounds"
                )

        return self


class MacroScenarioRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    name: str = Field(
        min_length=1,
        max_length=120,
    )

    baseline_run_id: str = Field(
        min_length=1,
        max_length=128,
    )

    origin: date

    shocks: tuple[MacroShock, ...] = Field(
        default_factory=tuple,
        max_length=10,
    )

    allow_provisional: bool = False

    @model_validator(mode="after")
    def validate_request(self):

        if self.origin.day != 1:
            raise ValueError(
                "Origin must be month-start"
            )

        if not self.name.strip():
            raise ValueError(
                "Scenario name required"
            )

        identifiers = [
            shock.shock_id
            for shock in self.shocks
        ]

        if len(identifiers) != len(set(identifiers)):
            raise ValueError(
                "Duplicate macro shock IDs"
            )

        for shock in self.shocks:

            if shock.start <= self.origin:

                raise ValueError(
                    "Historical macro modification forbidden"
                )

        return self
