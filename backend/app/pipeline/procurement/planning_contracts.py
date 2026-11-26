
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
    field_validator,
)

from app.pipeline.procurement.contracts import (
    ProcurementRequest,
)


class DemandSource(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    kind: Literal[
        "baseline",
        "direct_scenario",
        "macro_scenario",
    ]

    baseline_run_id: str = Field(
        min_length=1,
        max_length=128,
    )

    scenario_id: str | None = None

    @model_validator(mode="after")
    def validate_source(self):

        if self.kind == "baseline":

            if self.scenario_id is not None:

                raise ValueError(
                    "Baseline must not contain scenario ID"
                )

        else:

            if self.scenario_id is None:

                raise ValueError(
                    "Scenario identifier required"
                )

            try:

                UUID(self.scenario_id)

            except ValueError as error:

                raise ValueError(
                    "Invalid scenario identifier"
                ) from error

        return self


class ProcurementPlanRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    name: str = Field(
        min_length=1,
        max_length=120,
    )

    planning_date: date

    source: DemandSource

    records: tuple[
        ProcurementRequest, ...
    ] = Field(
        min_length=1,
        max_length=1000,
    )

    input_reference: str = Field(
        min_length=1,
        max_length=1000,
    )

    allow_provisional: bool = False

    compare_with_baseline: bool = True

    @field_validator(
        "name",
        "input_reference",
    )
    @classmethod
    def validate_text(cls, value):

        value = value.strip()

        if not value:

            raise ValueError(
                "Planning description required"
            )

        return value

    @model_validator(mode="after")
    def validate_records(self):

        keys = []

        for record in self.records:

            inventory = record.inventory

            if inventory.as_of != self.planning_date:

                raise ValueError(
                    "Inventory snapshot date must match "
                    "the planning date"
                )

            keys.append((
                inventory.sku,
                inventory.region,
            ))

        if len(keys) != len(set(keys)):

            raise ValueError(
                "Duplicate SKU-region inventory records"
            )

        return self
