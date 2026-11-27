
from datetime import date
from enum import Enum
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


Identifier = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=256,
    ),
]

SignalCode = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=128,
        pattern=r"^[a-z][a-z0-9_]*$",
    ),
]


class Source(str, Enum):

    DATA_QUALITY = "data_quality"
    DEMAND_ANOMALY = "demand_anomaly"
    FORECAST = "forecast"
    PROCUREMENT = "procurement"
    LIFECYCLE = "lifecycle"
    STOCKOUT = "stockout"


class Severity(str, Enum):

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class Priority(str, Enum):

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    REVIEW = "review"


class EvidenceStatus(str, Enum):

    VERIFIED = "verified"
    PROVISIONAL = "provisional"
    UNVERIFIED = "unverified"


class ExceptionStatus(str, Enum):

    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"


class FrozenContract(BaseModel):

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        allow_inf_nan=False,
    )


class ExceptionScope(FrozenContract):

    sku: Identifier | None = None
    region: Identifier | None = None

    family: Identifier | None = None

    period_start: date | None = None
    period_end: date | None = None

    entity_reference: Identifier | None = None

    @model_validator(mode="after")
    def validate_period(self):

        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_end < self.period_start
        ):
            raise ValueError(
                "Exception period ends before it starts"
            )

        if (
            self.period_end is not None
            and self.period_start is None
        ):
            raise ValueError(
                "Period end requires period start"
            )

        return self


class EvidenceReference(FrozenContract):

    source: Source

    run_id: Identifier

    artifact: Identifier

    artifact_sha256: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    record_reference: Identifier

    status: EvidenceStatus

    provisional: bool = True

    @field_validator("artifact")
    @classmethod
    def validate_artifact(cls, value):

        normalized = value.replace("\\", "/")

        parts = normalized.split("/")

        if (
            normalized.startswith("/")
            or ":" in normalized
            or any(
                part in {"", ".", ".."}
                for part in parts
            )
        ):
            raise ValueError(
                "Invalid logical artifact reference"
            )

        return normalized

    @model_validator(mode="after")
    def validate_status(self):

        if (
            self.provisional
            and self.status == EvidenceStatus.VERIFIED
        ):
            raise ValueError(
                "Provisional source cannot be represented "
                "as verified business evidence"
            )

        return self


class ImpactMeasurement(FrozenContract):

    metric: SignalCode

    value: float

    unit: Identifier

    currency: str | None = Field(
        default=None,
        pattern=r"^[A-Z]{3}$",
    )

    @model_validator(mode="after")
    def validate_currency(self):

        if self.unit == "currency":

            if self.currency is None:
                raise ValueError(
                    "Currency measurement requires currency code"
                )

        elif self.currency is not None:

            raise ValueError(
                "Currency code requires currency measurement"
            )

        return self


class ExceptionSignal(FrozenContract):

    source: Source

    signal: SignalCode

    title: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=200,
        ),
    ]

    description: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=4000,
        ),
    ]

    scope: ExceptionScope

    severity: Severity = Severity.UNKNOWN

    evidence: Annotated[
        tuple[EvidenceReference, ...],
        Field(min_length=1, max_length=1000),
    ]

    impacts: tuple[ImpactMeasurement, ...] = ()

    recommended_review: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=2000,
        ),
    ]

    automatic_action: Literal[False] = False

    @model_validator(mode="after")
    def validate_source(self):

        if any(
            item.source != self.source
            for item in self.evidence
        ):
            raise ValueError(
                "Signal evidence source mismatch"
            )

        keys = [
            (
                item.metric,
                item.unit,
                item.currency,
            )
            for item in self.impacts
        ]

        if len(keys) != len(set(keys)):

            raise ValueError(
                "Duplicate impact measurements"
            )

        return self


class NormalizedException(FrozenContract):

    exception_id: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    group_id: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    source: Source

    signal: SignalCode

    title: str

    description: str

    scope: ExceptionScope

    severity: Severity

    priority: Priority

    priority_reason: str

    evidence_status: EvidenceStatus

    evidence: tuple[EvidenceReference, ...]

    impacts: tuple[ImpactMeasurement, ...] = ()

    recommended_review: str

    duplicate_count: int = Field(ge=1)

    status: ExceptionStatus = ExceptionStatus.OPEN

    automatic_action: Literal[False] = False

    production_ready: Literal[False] = False
