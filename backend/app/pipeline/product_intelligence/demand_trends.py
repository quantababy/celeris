
import math

import pandas as pd

from app.pipeline.product_intelligence.contracts import (
    SERIES_KEYS,
    month_start,
    prepare_history,
    nullable_sum,
    percent_change,
)


class DemandTrendEngine:

    def __init__(
        self,
        comparison_months=6,
        seasonal_lag_months=12,
        minimum_pair_coverage=0.80,
        growth_threshold_pct=15.0,
        decline_threshold_pct=-15.0,
        minimum_positive_months=3,
        intermittent_adi_threshold=1.32,
        eligible_methods=None,
        exclude_structural_periods=True,
    ):

        if not 1 <= comparison_months <= 12:
            raise ValueError("Invalid comparison window")

        if seasonal_lag_months < comparison_months:
            raise ValueError("Comparison windows overlap")

        if not 0 < minimum_pair_coverage <= 1:
            raise ValueError("Invalid coverage threshold")

        if not (
            decline_threshold_pct < 0
            < growth_threshold_pct
        ):
            raise ValueError("Invalid growth thresholds")

        if not 1 <= minimum_positive_months <= comparison_months:
            raise ValueError("Invalid positive-month threshold")

        self.window = comparison_months
        self.lag = seasonal_lag_months
        self.minimum_pairs = math.ceil(
            comparison_months * minimum_pair_coverage
        )

        self.growth_threshold = growth_threshold_pct
        self.decline_threshold = decline_threshold_pct
        self.minimum_positive = minimum_positive_months
        self.adi_threshold = intermittent_adi_threshold

        self.methods = set(
            eligible_methods or [
                "observed_proxy",
                "stockout_accounting",
            ]
        )

        self.exclude_structural = exclude_structural_periods

    def eligible(self, frame):

        mask = frame["demand_method"].isin(
            self.methods
        )

        if self.exclude_structural:

            mask &= ~frame["row_status"].isin([
                "structural",
                "structural_zero",
            ])

        return frame["Demand_Unconstrained"].where(mask)

    def evaluate(self, frame, as_of):

        origin = month_start(as_of)

        frame = frame.loc[
            frame["Date"].le(origin)
        ].copy()

        frame["eligible_demand"] = self.eligible(
            frame
        )

        series = frame.set_index(
            "Date"
        )["eligible_demand"]

        recent_dates = pd.date_range(
            end=origin,
            periods=self.window,
            freq="MS",
        )

        prior_dates = recent_dates - pd.DateOffset(
            months=self.lag
        )

        recent = series.reindex(recent_dates)
        previous = series.reindex(prior_dates)

        previous.index = recent.index

        mask = recent.notna() & previous.notna()

        comparable = int(mask.sum())

        recent_total = nullable_sum(
            recent.loc[mask]
        )

        previous_total = nullable_sum(
            previous.loc[mask]
        )

        growth = (
            percent_change(
                previous_total,
                recent_total,
            )
            if comparable >= self.minimum_pairs
            else None
        )

        known = int(recent.notna().sum())

        positive = int(
            recent.gt(0).fillna(False).sum()
        )

        adi = (
            self.window / positive
            if positive and known == self.window
            else None
        )

        behavior = "insufficient_evidence"

        if comparable >= self.minimum_pairs:

            if recent_total == 0 and previous_total == 0:
                behavior = "dormant"

            elif previous_total == 0 and recent_total > 0:
                behavior = "emerging"

            elif (
                growth is not None
                and growth <= self.decline_threshold
            ):
                behavior = "decline"

            elif (
                positive < self.minimum_positive
                or (
                    adi is not None
                    and adi >= self.adi_threshold
                )
            ):
                behavior = "intermittent"

            elif (
                growth is not None
                and growth >= self.growth_threshold
            ):
                behavior = "growth"

            else:
                behavior = "stable"

        return {
            "as_of": str(origin.date()),

            "demand_behavior": behavior,

            "comparison_months": self.window,

            "comparable_months": comparable,

            "comparison_coverage":
                comparable / self.window,

            "recent_known_months": known,

            "recent_positive_months": positive,

            "recent_known_units":
                nullable_sum(recent),

            "recent_comparable_units":
                recent_total,

            "prior_comparable_units":
                previous_total,

            "yoy_growth_pct": growth,

            "recent_adi": adi,

            "observed_proxy_months": int(
                frame.loc[
                    frame["Date"].isin(recent_dates),
                    "demand_method",
                ].eq("observed_proxy").sum()
            ),

            "stockout_adjusted_months": int(
                frame.loc[
                    frame["Date"].isin(recent_dates),
                    "demand_method",
                ].eq("stockout_accounting").sum()
            ),

            "trend_method":
                "seasonally_matched_demand_comparison",

            "causal_claim": False,
        }

    def run(self, history, as_of):

        history = prepare_history(history)

        records = []

        for key, group in history.groupby(
            SERIES_KEYS,
            sort=False,
        ):

            records.append({
                "SKU_ID": key[0],
                "Region": key[1],

                **self.evaluate(
                    group,
                    as_of,
                ),
            })

        return pd.DataFrame(records)
