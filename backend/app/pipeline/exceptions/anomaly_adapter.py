
import re

from app.pipeline.exceptions.adapter_base import (
    ExceptionAdapter,
    optional_text,
    optional_date,
    measurement,
    record_reference,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceIntegrityError,
)


ARTIFACT = "reports/anomaly_register.parquet"

REQUIRED_COLUMNS = (
    "Date",
    "SKU_ID",
    "Region",
    "final_anomaly",
    "final_resolution",
    "final_category",
    "Units_Observed",
    "Demand_Unconstrained",
    "Demand_Adjustment",
)

KEYS = [
    "Date",
    "SKU_ID",
    "Region",
]


class DemandAnomalyExceptionAdapter:

    def __init__(
        self,
        registry,
        maximum_rows=500000,
    ):

        self.registry = registry

        self.maximum_rows = maximum_rows

    def collect(
        self,
        root,
        manifest,
    ):

        frame, artifact = self.registry.read(

            source="demand_anomaly",

            root=root,

            manifest=manifest,

            name=ARTIFACT,

            required_columns=REQUIRED_COLUMNS,

            maximum_rows=self.maximum_rows,
        )

        if frame[KEYS].isna().any().any():

            raise ExceptionSourceIntegrityError(
                "Missing anomaly business keys"
            )

        if frame.duplicated(KEYS).any():

            raise ExceptionSourceIntegrityError(
                "Duplicate anomaly business keys"
            )

        adapter = ExceptionAdapter(
            self.registry,
            artifact,
        )

        signals = []

        skipped = 0

        for row in frame.to_dict(
            orient="records"
        ):

            code = optional_text(
                row["final_anomaly"]
            )

            resolution = optional_text(
                row["final_resolution"]
            )

            if (
                code is None

                or not re.fullmatch(
                    r"A(?:0?[1-9]|1[0-4])",
                    code,
                )
            ):

                raise ExceptionSourceIntegrityError(
                    f"Invalid final anomaly: {code}"
                )

            code = f"A{int(code[1:])}"

            if resolution is None:

                raise ExceptionSourceIntegrityError(
                    "Missing anomaly resolution"
                )

            if (
                resolution == "expected_pattern"

                or code == "A13"
            ):

                skipped += 1

                continue

            sku = optional_text(
                row["SKU_ID"]
            )

            region = optional_text(
                row["Region"]
            )

            period = optional_date(
                row["Date"]
            )

            if not sku or not region or period is None:

                raise ExceptionSourceIntegrityError(
                    "Invalid anomaly business keys"
                )

            category = (
                optional_text(
                    row["final_category"]
                )

                or "unclassified"
            )

            signals.append(

                adapter.build(

                    signal=(
                        "demand_anomaly_"
                        + code.casefold()
                    ),

                    title=(
                        f"Demand anomaly {code}: "
                        f"{category}"
                    )[:200],

                    description=(
                        f"WS2 identified {code} for "
                        f"{sku} in {region}. "
                        f"Final resolution: {resolution}. "
                        "The anomaly is analytical evidence "
                        "rather than an independently "
                        "confirmed business cause."
                    ),

                    recommended_review=(
                        "Inspect historical demand, event "
                        "attribution and source evidence "
                        "before changing the forecast."
                    ),

                    reference=record_reference(

                        sku=sku,

                        region=region,

                        date=period,
                    ),

                    sku=sku,

                    region=region,

                    period_start=period,

                    period_end=period,

                    severity="medium",

                    impacts=(

                        measurement(

                            "observed_units",

                            row["Units_Observed"],
                        ),

                        measurement(

                            "unconstrained_units",

                            row["Demand_Unconstrained"],
                        ),

                        measurement(

                            "demand_adjustment",

                            row["Demand_Adjustment"],
                        ),
                    ),

                    business_evidence_verified=False,
                )
            )

        return {

            "signals": signals,

            "source_rows": len(frame),

            "emitted_signals": len(signals),

            "skipped_rows": skipped,

            "run_id": artifact.run_id,

            "artifact": ARTIFACT,

            "provisional": artifact.provisional,
        }
