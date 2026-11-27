
import math

import pandas as pd

from app.pipeline.exceptions.contracts import (
    ExceptionScope,
    ExceptionSignal,
    ImpactMeasurement,
    Severity,
)

from app.pipeline.exceptions.identity import (
    stable_hash,
)


def optional_text(value):

    if value is None or pd.isna(value):

        return None

    result = str(value).strip()

    return result or None


def optional_number(value):

    if value is None or pd.isna(value):

        return None

    if isinstance(value, bool):

        raise ValueError(
            "Boolean is not a numerical impact"
        )

    result = float(value)

    if not math.isfinite(result):

        raise ValueError(
            "Nonfinite source impact"
        )

    return result


def optional_date(value):

    if value is None or pd.isna(value):

        return None

    result = pd.Timestamp(value)

    if pd.isna(result):

        return None

    if result.tzinfo is not None:

        raise ValueError(
            "Timezone-aware business date unsupported"
        )

    return result.date()


def strict_flag(value):

    if value is None or pd.isna(value):

        return None

    text = str(value).strip().casefold()

    if text in {"true", "1"}:
        return True

    if text in {"false", "0"}:
        return False

    raise ValueError(
        f"Invalid source Boolean: {value}"
    )


def record_reference(**fields):

    normalized = {

        key: optional_text(value)

        for key, value in fields.items()
    }

    return "record:" + stable_hash(
        normalized
    )


def measurement(
    metric,
    value,
    unit="units",
    currency=None,
):

    number = optional_number(value)

    if number is None:

        return None

    return ImpactMeasurement(

        metric=metric,

        value=number,

        unit=unit,

        currency=currency,
    )


class ExceptionAdapter:

    def __init__(
        self,
        registry,
        artifact,
    ):

        self.registry = registry

        self.artifact = artifact

    def build(
        self,
        signal,
        title,
        description,
        recommended_review,
        reference,
        sku=None,
        region=None,
        family=None,
        period_start=None,
        period_end=None,
        entity_reference=None,
        severity=Severity.UNKNOWN,
        impacts=(),
        business_evidence_verified=False,
    ):

        scope = ExceptionScope(

            sku=optional_text(sku),

            region=optional_text(region),

            family=optional_text(family),

            period_start=optional_date(
                period_start
            ),

            period_end=optional_date(
                period_end
            ),

            entity_reference=optional_text(
                entity_reference
            ),
        )

        evidence = self.registry.evidence(

            self.artifact,

            reference,

            business_evidence_verified=(
                business_evidence_verified
            ),
        )

        return ExceptionSignal(

            source=self.artifact.source,

            signal=signal,

            title=title,

            description=description,

            scope=scope,

            severity=severity,

            evidence=(evidence,),

            impacts=tuple(

                item

                for item in impacts

                if item is not None
            ),

            recommended_review=(
                recommended_review
            ),

            automatic_action=False,
        )
