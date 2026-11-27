
import pandas as pd

from app.pipeline.product_intelligence.contracts import (
    KEYS,
    prepare_history,
    require_columns,
    nullable_sum,
)


STOCKOUT_COLUMNS = {
    "stockout_accounting_status",
    "stockout_detected",
    "stockout_shipped",
    "stockout_backordered",
    "stockout_lost_sales",
    "stockout_carried_in",
    "requested_demand",
    "final_anomaly",
}


class StockoutAnalytics:

    def __init__(
        self,
        confirmed_anomaly_code="A13",
        accounting_methods=None,
        preserve_signed_adjustments=True,
        preserve_unknown_demand=True,
    ):

        if not (
            preserve_signed_adjustments
            and preserve_unknown_demand
        ):
            raise ValueError(
                "Unsafe stockout analytical configuration"
            )

        self.confirmed_code = confirmed_anomaly_code

        self.methods = set(
            accounting_methods or [
                "stockout_accounting",
                "accounting_only",
            ]
        )

    @staticmethod
    def parse_flag(value):

        if pd.isna(value):
            return None

        text = str(value).strip().casefold()

        if text in {"true", "1"}:
            return True

        if text in {"false", "0"}:
            return False

        raise ValueError(
            "Invalid stockout evidence flag"
        )

    def prepare(self, history):

        require_columns(
            history,
            STOCKOUT_COLUMNS,
        )

        frame = prepare_history(history)

        structural = frame["row_status"].isin([
            "structural",
            "structural_zero",
        ])

        accounting = frame[
            "stockout_accounting_status"
        ].astype("string")

        valid = accounting.eq(
            "valid"
        ).fillna(False)

        invalid = accounting.eq(
            "invalid"
        ).fillna(False)

        detected = frame["stockout_detected"].map(
            self.parse_flag
        ).eq(True)

        confirmed = (

            frame["final_anomaly"]
            .eq(self.confirmed_code)
            .fillna(False)

            & valid

            & detected

            & frame["demand_method"].isin(
                self.methods
            )

            & frame["Demand_Unconstrained"].notna()

            & ~structural
        )

        category = pd.Series(
            "no_accounting_evidence",
            index=frame.index,
            dtype="string",
        )

        category.loc[
            valid
        ] = "valid_non_stockout_accounting"

        category.loc[
            valid & detected
        ] = "unconfirmed_stockout_signal"

        category.loc[
            invalid
        ] = "invalid_accounting"

        category.loc[
            confirmed
        ] = "confirmed_stockout"

        category.loc[
            structural
        ] = "structural"

        frame["stockout_category"] = category

        frame["confirmed_stockout"] = confirmed

        frame["comparable_demand"] = (

            frame["Units_Observed"].notna()

            & frame["Demand_Unconstrained"].notna()

            & ~structural
        )

        return frame

    def summarize(self, frame):

        active = frame.loc[
            frame["stockout_category"].ne("structural")
        ]

        comparable = active.loc[
            active["comparable_demand"]
        ]

        confirmed = active.loc[
            active["confirmed_stockout"]
        ]

        accounted = active.loc[
            active["demand_method"].isin(self.methods)
            & active["stockout_accounting_status"]
                .eq("valid").fillna(False)
            & active["Demand_Unconstrained"].notna()
        ]

        known = int(
            active["Demand_Unconstrained"]
            .notna().sum()
        )

        adjustment = pd.to_numeric(
            comparable["Demand_Adjustment"],
            errors="raise",
        )

        accounting_adjustment = pd.to_numeric(
            accounted["Demand_Adjustment"],
            errors="raise",
        )

        def accounting_sum(column):

            values = pd.to_numeric(
                accounted[column],
                errors="raise",
            )

            if values.lt(0).fillna(False).any():
                raise ValueError(
                    f"Negative accounting units: {column}"
                )

            return nullable_sum(values)

        return {

            "grid_rows": len(frame),

            "active_rows": len(active),

            "structural_rows":
                len(frame) - len(active),

            "known_demand_rows": known,

            "unknown_demand_rows":
                len(active) - known,

            "demand_coverage": (

                known / len(active)
                if len(active)
                else None
            ),

            "confirmed_stockout_rows":
                len(confirmed),

            "unconfirmed_stockout_rows": int(
                active["stockout_category"]
                .eq("unconfirmed_stockout_signal")
                .sum()
            ),

            "invalid_accounting_rows": int(
                active["stockout_category"]
                .eq("invalid_accounting")
                .sum()
            ),

            "no_accounting_evidence_rows": int(
                active["stockout_category"]
                .eq("no_accounting_evidence")
                .sum()
            ),

            "valid_accounting_rows": int(
                active["stockout_accounting_status"]
                .eq("valid").sum()
            ),

            "reconciled_accounting_rows":
                len(accounted),

            "comparable_demand_rows":
                len(comparable),

            "observed_comparable_units":
                nullable_sum(
                    comparable["Units_Observed"]
                ),

            "unconstrained_comparable_units":
                nullable_sum(
                    comparable["Demand_Unconstrained"]
                ),

            "net_demand_adjustment":
                nullable_sum(adjustment),

            "accounting_net_adjustment":
                nullable_sum(accounting_adjustment),

            "positive_accounting_adjustments":
                nullable_sum(
                    accounting_adjustment[
                        accounting_adjustment.gt(0)
                    ]
                ),

            "negative_accounting_adjustments":
                nullable_sum(
                    accounting_adjustment[
                        accounting_adjustment.lt(0)
                    ]
                ),

            "accounting_lost_sales_units":
                accounting_sum("stockout_lost_sales"),

            "accounting_backordered_units":
                accounting_sum("stockout_backordered"),

            "accounting_carried_in_units":
                accounting_sum("stockout_carried_in"),

            "lost_sales_coverage_verified": False,

            "stockout_probability": None,

            "category_counts": {

                str(key): int(value)

                for key, value in (
                    frame["stockout_category"]
                    .value_counts()
                    .items()
                )
            },

            "production_ready": False,
        }

    def run(self, history):

        frame = self.prepare(history)

        summary = self.summarize(frame)

        monthly = []

        for date, group in frame.groupby(
            "Date",
            sort=True,
        ):

            monthly.append({

                "Date": date,

                **self.summarize(group),
            })

        series = []

        for key, group in frame.groupby(
            ["SKU_ID", "Region"],
            sort=False,
        ):

            series.append({

                "SKU_ID": key[0],

                "Region": key[1],

                **self.summarize(group),
            })

        review = frame.loc[

            frame["stockout_category"].isin([

                "confirmed_stockout",

                "unconfirmed_stockout_signal",

                "invalid_accounting",
            ])

        ].copy()

        review = review.sort_values(
            ["Date", "SKU_ID", "Region"],
            ascending=[False, True, True],
        )

        return {

            "summary": summary,

            "monthly": pd.DataFrame(monthly),

            "series": pd.DataFrame(series),

            "review": review,

            "records": frame,
        }
