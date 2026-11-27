
import re

from app.pipeline.exceptions.adapter_base import (
    ExceptionAdapter,
    optional_text,
    optional_date,
    strict_flag,
    record_reference,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceIntegrityError,
)


ARTIFACT = "lifecycle/review_queue.parquet"

KEYS = [
    "SKU_ID",
    "Region",
    "signal",
]

REQUIRED_COLUMNS = (
    *KEYS,

    "priority",

    "recommended_review",

    "automatic_action",
)

EXCLUDED_SIGNALS = {

    "historical_stockout",

    "incomplete_forecast",
}

PRIORITY_TO_SEVERITY = {

    "high": "high",

    "medium": "medium",

    "review": "unknown",
}


class LifecycleExceptionAdapter:

    def __init__(
        self,
        registry,
        maximum_rows=100000,
    ):

        self.registry = registry

        self.maximum_rows = maximum_rows

    def collect(
        self,
        root,
        manifest,
    ):

        frame, artifact = self.registry.read(

            source="lifecycle",

            root=root,

            manifest=manifest,

            name=ARTIFACT,

            required_columns=REQUIRED_COLUMNS,

            maximum_rows=self.maximum_rows,
        )

        as_of = optional_date(
            manifest.get("as_of")
        )

        if as_of is None:

            raise ExceptionSourceIntegrityError(
                "Missing lifecycle analytical cutoff"
            )

        if frame[KEYS].isna().any().any():

            raise ExceptionSourceIntegrityError(
                "Missing lifecycle review keys"
            )

        if frame.duplicated(KEYS).any():

            raise ExceptionSourceIntegrityError(
                "Duplicate lifecycle review keys"
            )

        adapter = ExceptionAdapter(
            self.registry,
            artifact,
        )

        signals = []

        excluded = {}

        for row in frame.to_dict(
            orient="records"
        ):

            sku = optional_text(
                row["SKU_ID"]
            )

            region = optional_text(
                row["Region"]
            )

            code = optional_text(
                row["signal"]
            )

            priority = optional_text(
                row["priority"]
            )

            review = optional_text(
                row["recommended_review"]
            )

            automatic = strict_flag(
                row["automatic_action"]
            )

            if (
                not sku
                or not region
                or not code
                or not review
            ):

                raise ExceptionSourceIntegrityError(
                    "Incomplete lifecycle review evidence"
                )

            if not re.fullmatch(

                r"[a-z][a-z0-9_]{0,127}",

                code,
            ):

                raise ExceptionSourceIntegrityError(
                    "Invalid lifecycle signal code"
                )

            if priority not in PRIORITY_TO_SEVERITY:

                raise ExceptionSourceIntegrityError(
                    "Unknown lifecycle review priority"
                )

            if automatic is not False:

                raise ExceptionSourceIntegrityError(
                    "Unexpected automatic lifecycle action"
                )

            if code in EXCLUDED_SIGNALS:

                excluded[code] = (
                    excluded.get(code, 0) + 1
                )

                continue

            reference = record_reference(

                sku=sku,

                region=region,

                signal=code,
            )

            signals.append(

                adapter.build(

                    signal=code,

                    title=code.replace(
                        "_", " "
                    ).capitalize(),

                    description=(

                        f"Product intelligence review "

                        f"as of {as_of}. "

                        f"Upstream review priority: "

                        f"{priority}. "

                        "Review evidence before modifying "

                        "product, forecast or inventory "

                        "assumptions."
                    ),

                    recommended_review=review[:2000],

                    reference=reference,

                    sku=sku,

                    region=region,

                    period_start=as_of,

                    period_end=as_of,

                    severity=PRIORITY_TO_SEVERITY[
                        priority
                    ],

                    # This queue contains review
                    # recommendations rather than
                    # independently verified impacts.

                    business_evidence_verified=False,
                )
            )

        return {

            "signals": signals,

            "source_rows": len(frame),

            "emitted_signals": len(signals),

            "skipped_rows": sum(
                excluded.values()
            ),

            "excluded_signals": excluded,

            "run_id": artifact.run_id,

            "artifact": ARTIFACT,

            "provisional": artifact.provisional,
        }
