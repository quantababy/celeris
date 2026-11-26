
from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


MAX_UNITS = 2147483647


class InventoryPosition(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        frozen=True,
    )

    sku: str = Field(
        min_length=1,
        max_length=128,
    )

    region: str = Field(
        min_length=1,
        max_length=128,
    )

    as_of: date

    on_hand: int = Field(
        ge=0,
        le=MAX_UNITS,
    )

    on_order: int = Field(
        ge=0,
        le=MAX_UNITS,
    )

    backorders: int = Field(
        ge=0,
        le=MAX_UNITS,
    )

    @field_validator("sku", "region")
    @classmethod
    def normalize_identifier(cls, value):

        value = value.strip()

        if not value:
            raise ValueError(
                "Blank inventory identifier"
            )

        return value

    @property
    def inventory_position(self):

        return (
            self.on_hand
            + self.on_order
            - self.backorders
        )


class SupplierPolicy(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        frozen=True,
    )

    lead_time_days: int = Field(
        ge=1,
        le=365,
    )

    review_days: int = Field(
        ge=0,
        le=180,
    )

    minimum_order_quantity: int = Field(
        ge=0,
        le=MAX_UNITS,
    )

    pack_size: int = Field(
        ge=1,
        le=MAX_UNITS,
    )

    maximum_order_quantity: int | None = Field(
        default=None,
        ge=1,
        le=MAX_UNITS,
    )

    unit_cost: float | None = Field(
        default=None,
        ge=0,
        le=1e9,
    )

    currency: str | None = Field(
        default=None,
        pattern=r"^[A-Z]{3}$",
    )

    @model_validator(mode="after")
    def validate_policy(self):

        if (
            self.maximum_order_quantity
            is not None

            and self.maximum_order_quantity
            < self.minimum_order_quantity
        ):

            raise ValueError(
                "Maximum order below MOQ"
            )

        if (
            (self.unit_cost is None)
            != (self.currency is None)
        ):

            raise ValueError(
                "Cost and currency must be supplied together"
            )

        return self


class SafetyStockPolicy(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        frozen=True,
    )

    method: Literal[
        "manual",
        "normal_daily_error",
    ]

    manual_units: int | None = Field(
        default=None,
        ge=0,
        le=MAX_UNITS,
    )

    service_level: float | None = Field(
        default=None,
        ge=0.50,
        le=0.999,
    )

    daily_error_std: float | None = Field(
        default=None,
        ge=0,
        le=MAX_UNITS,
    )

    error_observations: int | None = Field(
        default=None,
        ge=1,
    )

    evidence_reference: str = Field(
        min_length=1,
        max_length=1000,
    )

    @field_validator("evidence_reference")
    @classmethod
    def evidence_required(cls, value):

        value = value.strip()

        if not value:
            raise ValueError(
                "Safety stock evidence required"
            )

        return value

    @model_validator(mode="after")
    def validate_method(self):

        if self.method == "manual":

            if self.manual_units is None:
                raise ValueError(
                    "Manual safety stock required"
                )

            if any(
                value is not None

                for value in [
                    self.service_level,
                    self.daily_error_std,
                    self.error_observations,
                ]
            ):

                raise ValueError(
                    "Ambiguous safety stock assumptions"
                )

        else:

            if self.manual_units is not None:

                raise ValueError(
                    "Manual buffer incompatible with error method"
                )

            if any(
                value is None

                for value in [
                    self.service_level,
                    self.daily_error_std,
                    self.error_observations,
                ]
            ):

                raise ValueError(
                    "Forecast error evidence required"
                )

        return self


class ProcurementRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    inventory: InventoryPosition

    supplier: SupplierPolicy

    safety_stock: SafetyStockPolicy
