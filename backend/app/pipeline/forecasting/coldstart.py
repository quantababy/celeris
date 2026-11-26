
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    prepare_forecast_keys,
    validate_predictions,
)


class ColdStartForecaster:

    def __init__(
        self,
        minimum_history_months=6,
        predecessor_transfer_factor=1.0,
        minimum_peer_coverage=0.75,
        allow_portfolio_fallback=False,
    ):

        if minimum_history_months < 1:

            raise ValueError(
                "Invalid minimum history"
            )

        if (
            not np.isfinite(
                predecessor_transfer_factor
            )
            or predecessor_transfer_factor <= 0
        ):

            raise ValueError(
                "Invalid predecessor transfer factor"
            )

        if not 0 < minimum_peer_coverage <= 1:

            raise ValueError(
                "Invalid peer coverage"
            )

        self.minimum_history = (
            minimum_history_months
        )

        self.transfer_factor = (
            predecessor_transfer_factor
        )

        self.minimum_coverage = (
            minimum_peer_coverage
        )

        self.allow_portfolio = (
            allow_portfolio_fallback
        )

    @staticmethod
    def number(value):

        try:

            value = float(value)

        except (
            ValueError,
            TypeError,
        ):

            return np.nan

        if (
            not np.isfinite(value)
            or value < 0
        ):

            return np.nan

        return value

    def estimate(self, row):

        count = self.number(
            row.get(
                "rolling_12_count",
                np.nan,
            )
        )

        if (
            np.isfinite(count)
            and count >= self.minimum_history
        ):

            return (
                np.nan,
                "unavailable",
            )

        predecessor = self.number(
            row.get(
                "predecessor_rolling_6_mean",
                np.nan,
            )
        )

        if np.isfinite(predecessor):

            value = (
                predecessor
                * self.transfer_factor
            )

            if np.isfinite(value):

                return (
                    value,
                    "predecessor_mean",
                )

        levels = [
            "family_region",
            "family",
        ]

        if self.allow_portfolio:

            levels.append("portfolio")

        for level in levels:

            prefix = (
                f"hierarchy_{level}"
            )

            coverage = self.number(
                row.get(
                    f"{prefix}_coverage",
                    np.nan,
                )
            )

            mean = self.number(
                row.get(
                    f"{prefix}_peer_mean",
                    np.nan,
                )
            )

            if (
                np.isfinite(coverage)
                and coverage >= self.minimum_coverage
                and coverage <= 1
                and np.isfinite(mean)
            ):

                return (
                    mean,
                    f"{level}_peer_mean",
                )

        return (
            np.nan,
            "unavailable",
        )

    def predict(self, features):

        frame = prepare_forecast_keys(
            features
        )

        result = frame[
            FORECAST_KEYS
        ].copy()

        estimates = [
            self.estimate(row)

            for row in frame.to_dict(
                orient="records"
            )
        ]

        result["Model"] = "coldstart"

        result["Prediction"] = [
            value
            for value, _ in estimates
        ]

        result["Method"] = [
            method
            for _, method in estimates
        ]

        validate_predictions(result)

        return result
