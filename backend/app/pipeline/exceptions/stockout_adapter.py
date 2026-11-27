
from app.pipeline.exceptions.adapter_base import (
    ExceptionAdapter,
    optional_text,
    optional_date,
    strict_flag,
    measurement,
    record_reference,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceIntegrityError,
)


ARTIFACT = "stockouts/review.parquet"

KEYS = [
    "Date",
    "SKU_ID",
    "Region",
]

REQUIRED_COLUMNS = (
    *KEYS,

    "stockout_category",

    "confirmed_stockout",

    "stockout_accounting_status",

    "Units_Observed",

    "Demand_Unconstrained",

    "Demand_Adjustment",

    "stockout_lost_sales",

    "stockout_backordered",

    "stockout_carried_in",

    "requested_demand",

    "demand_method",
)


RULES = {

    "confirmed_stockout": {

        "title":
            "Confirmed historical stockout",

        "severity":
            "medium",

        "review":
            "Review reconciled demand, lost sales "
            "and historical backlog evidence.",
    },

    "unconfirmed_stockout_signal": {

        "title":
            "Unconfirmed stockout signal",

        "severity":
            "unknown",

        "review":
            "Confirm source accounting and shipment "
            "reconciliation before attributing "
            "demand loss to supply constraints.",
    },

    "invalid_accounting": {

        "title":
            "Invalid stockout accounting",

        "severity":
            "medium",

        "review":
            "Correct or verify stockout accounting "
            "before using reconstructed demand.",
    },
}


class StockoutExceptionAdapter:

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

            source="stockout",

            root=root,

            manifest=manifest,

            name=ARTIFACT,

            required_columns=REQUIRED_COLUMNS,

            maximum_rows=self.maximum_rows,
        )

        if frame[KEYS].isna().any().any():

            raise ExceptionSourceIntegrityError(
                "Missing stockout business keys"
            )

        if frame.duplicated(KEYS).any():

            raise ExceptionSourceIntegrityError(
                "Duplicate stockout business keys"
            )

        adapter = ExceptionAdapter(
            self.registry,
            artifact,
        )

        signals = []

        for row in frame.to_dict(
            orient="records"
        ):

            category = optional_text(
                row["stockout_category"]
            )

            if category not in RULES:

                raise ExceptionSourceIntegrityError(
                    f"Unknown stockout review category: "
                    f"{category}"
                )

            confirmed = strict_flag(
                row["confirmed_stockout"]
            )

            accounting = optional_text(
                row["stockout_accounting_status"]
            )

            if category == "confirmed_stockout":

                if (
                    confirmed is not True

                    or accounting != "valid"
                ):

                    raise ExceptionSourceIntegrityError(
                        "Conflicting confirmed stockout evidence"
                    )

            elif confirmed is True:

                raise ExceptionSourceIntegrityError(
                    "Unexpected confirmed stockout flag"
                )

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
                    "Invalid stockout business keys"
                )

            rule = RULES[category]

            # Only publish accounting quantities as
            # impact evidence for reconciled stockouts.

            impacts = ()

            if category == "confirmed_stockout":

                impacts = (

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

                    measurement(

                        "known_lost_sales",

                        row["stockout_lost_sales"],
                    ),

                    measurement(

                        "known_backorders",

                        row["stockout_backordered"],
                    ),

                    measurement(

                        "carried_in_backlog",

                        row["stockout_carried_in"],
                    ),
                )

            signals.append(

                adapter.build(

                    signal=category,

                    title=rule["title"],

                    description=(

                        f"Stockout category: {category}. "

                        f"Accounting status: {accounting}. "

                        f"Demand method: "
                        f"{row['demand_method']}. "

                        "Historical evidence does not "
                        "establish a current inventory "
                        "shortage or stockout probability."
                    ),

                    recommended_review=rule["review"],

                    reference=record_reference(

                        sku=sku,

                        region=region,

                        date=period,
                    ),

                    sku=sku,

                    region=region,

                    period_start=period,

                    period_end=period,

                    severity=rule["severity"],

                    impacts=impacts,

                    business_evidence_verified=(

                        category == "confirmed_stockout"

                        and confirmed is True

                        and accounting == "valid"
                    ),
                )
            )

        return {

            "signals": signals,

            "source_rows": len(frame),

            "emitted_signals": len(signals),

            "skipped_rows": 0,

            "run_id": artifact.run_id,

            "artifact": ARTIFACT,

            "provisional": artifact.provisional,
        }
