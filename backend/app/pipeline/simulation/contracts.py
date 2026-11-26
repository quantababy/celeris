
from datetime import date

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ScenarioScope(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    sku: str | None = Field(
        default=None,
        max_length=128,
    )

    region: str | None = Field(
        default=None,
        max_length=128,
    )

    family: str | None = Field(
        default=None,
        max_length=128,
    )

    start: date | None = None

    end: date | None = None

    @field_validator(
        "sku",
        "region",
        "family",
    )
    @classmethod
    def validate_identifier(cls, value):

        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError(
                "Blank scope identifier"
            )

        return value

    @field_validator("start", "end")
    @classmethod
    def validate_month(cls, value):

        if value is not None and value.day != 1:

            raise ValueError(
                "Scenario dates must be month-start"
            )

        return value

    @model_validator(mode="after")
    def validate_range(self):

        if (
            self.start is not None
            and self.end is not None
            and self.start > self.end
        ):

            raise ValueError(
                "Invalid scenario date range"
            )

        return self


class DemandShock(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    shock_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    name: str = Field(
        min_length=1,
        max_length=120,
    )

    percentage: float = Field(
        ge=-100,
        le=200,
    )

    scope: ScenarioScope = Field(
        default_factory=ScenarioScope
    )

    rationale: str = Field(
        min_length=1,
        max_length=1000,
    )

    @field_validator("name", "rationale")
    @classmethod
    def validate_text(cls, value):

        value = value.strip()

        if not value:
            raise ValueError(
                "Scenario description required"
            )

        return value


class ScenarioRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    name: str = Field(
        min_length=1,
        max_length=120,
    )

    baseline_run_id: str = Field(
        min_length=1,
        max_length=128,
    )

    shocks: list[DemandShock] = Field(
        default_factory=list,
        max_length=10,
    )

    allow_overlap: bool = False

    allow_provisional: bool = False

    @model_validator(mode="after")
    def validate_request(self):

        self.name = self.name.strip()

        if not self.name:
            raise ValueError(
                "Scenario name required"
            )

        identifiers = [
            shock.shock_id
            for shock in self.shocks
        ]

        if len(identifiers) != len(
            set(identifiers)
        ):

            raise ValueError(
                "Duplicate shock identifiers"
            )

        return self
