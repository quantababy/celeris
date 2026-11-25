
import numpy as np
import pandas as pd

from app.pipeline.features.calendar import (
    CalendarFeatures,
)

from app.pipeline.features.lifecycle import (
    LifecycleFeatures,
)


SERIES_KEYS = ["SKU_ID", "Region"]

ORIGIN_KEYS = [
    "Origin",
    *SERIES_KEYS,
]

DIRECT_KEYS = [
    *ORIGIN_KEYS,
    "Horizon",
]


class OriginBuilder:

    def __init__(
        self,
        horizon=19,
        minimum_training_history_months=12,
        maximum_output_rows=10000000,
        include_unavailable_targets=False,
    ):

        if not isinstance(horizon, int) or horizon < 1:
            raise ValueError(
                "Horizon must be a positive integer"
            )

        if minimum_training_history_months < 0:
            raise ValueError(
                "Invalid minimum history"
            )

        if maximum_output_rows < 1:
            raise ValueError(
                "Invalid maximum output size"
            )

        self.horizon = horizon

        self.minimum_history = (
            minimum_training_history_months
        )

        self.maximum_rows = maximum_output_rows

        self.include_unknown = (
            include_unavailable_targets
        )

    @staticmethod
    def month(value):

        return (
            pd.Timestamp(value)
            .to_period("M")
            .to_timestamp()
        )

    def expand(
        self,
        snapshots: pd.DataFrame,
    ) -> pd.DataFrame:

        if snapshots.duplicated(
            ORIGIN_KEYS
        ).any():

            raise ValueError(
                "Duplicate feature snapshots"
            )

        total = (
            len(snapshots) * self.horizon
        )

        if total > self.maximum_rows:
            raise ValueError(
                "Direct feature expansion exceeds row limit"
            )

        result = snapshots.loc[
            snapshots.index.repeat(
                self.horizon
            )
        ].reset_index(drop=True)

        result["Horizon"] = np.tile(
            np.arange(
                1,
                self.horizon + 1,
                dtype=np.int16,
            ),
            len(snapshots),
        )

        origin = pd.to_datetime(
            result["Origin"]
        ).dt.to_period("M")

        result["Target_Date"] = (
            origin + result["Horizon"]
        ).dt.to_timestamp()

        result = CalendarFeatures().transform(
            result,
            date_column="Target_Date",
            prefix="target_",
        )

        result = (
            LifecycleFeatures.target_features(
                result
            )
        )

        return result

    def training(
        self,
        snapshots: pd.DataFrame,
        targets: pd.DataFrame,
        as_of,
        label_delay_months=0,
    ) -> pd.DataFrame:

        if label_delay_months < 0:
            raise ValueError(
                "Invalid target publication delay"
            )

        cutoff = self.month(as_of)

        label_cutoff = (
            cutoff - pd.DateOffset(
                months=label_delay_months
            )
        )

        candidates = snapshots[
            snapshots["Origin"].lt(
                label_cutoff
            )
            & snapshots["rolling_12_count"].ge(
                self.minimum_history
            )
        ].copy()

        expanded = self.expand(
            candidates
        )

        expanded = expanded.loc[
            expanded["Target_Date"].le(
                label_cutoff
            )
        ].copy()

        labels = targets[
            [
                "Date",
                *SERIES_KEYS,
                "history_demand",
            ]
        ].rename(
            columns={
                "Date": "Target_Date",
                "history_demand": "Target",
            }
        )

        if labels.duplicated(
            ["Target_Date", *SERIES_KEYS]
        ).any():

            raise ValueError(
                "Duplicate training target keys"
            )

        result = expanded.merge(
            labels,
            on=[
                "Target_Date",
                *SERIES_KEYS,
            ],
            how="left",
            validate="many_to_one",
        )

        result["Target_Available_Date"] = (
            result["Target_Date"]
            .dt.to_period("M")
            + label_delay_months
        ).dt.to_timestamp()

        if not self.include_unknown:

            result = result[
                result["Target"].notna()
            ].copy()

        result["dataset_role"] = "training"

        return result.reset_index(
            drop=True
        )

    def inference(
        self,
        snapshots: pd.DataFrame,
        forecast_keys: pd.DataFrame,
        origin,
    ) -> pd.DataFrame:

        origin = self.month(origin)

        requested = forecast_keys[
            [
                "Date",
                *SERIES_KEYS,
            ]
        ].copy()

        requested["Date"] = (
            pd.to_datetime(
                requested["Date"],
                errors="raise",
            ).dt.to_period("M")
            .dt.to_timestamp()
        )

        requested = requested.rename(
            columns={
                "Date": "Target_Date"
            }
        )

        if requested.isna().any().any():
            raise ValueError(
                "Missing forecast keys"
            )

        if requested.duplicated(
            ["Target_Date", *SERIES_KEYS]
        ).any():

            raise ValueError(
                "Duplicate forecast keys"
            )

        requested["Origin"] = origin

        requested["Horizon"] = (
            (
                requested["Target_Date"].dt.year
                - origin.year
            ) * 12

            + requested["Target_Date"].dt.month
            - origin.month
        )

        if not requested["Horizon"].between(
            1, self.horizon
        ).all():

            raise ValueError(
                "Forecast keys outside permitted horizon"
            )

        latest = snapshots[
            snapshots["Origin"].eq(origin)
        ].copy()

        result = requested.merge(
            latest,
            on=ORIGIN_KEYS,
            how="left",
            validate="many_to_one",
            indicator=True,
        )

        if result["_merge"].ne("both").any():

            raise ValueError(
                "Missing origin snapshot for forecast series"
            )

        result = result.drop(
            columns="_merge"
        )

        result = CalendarFeatures().transform(
            result,
            date_column="Target_Date",
            prefix="target_",
        )

        result = (
            LifecycleFeatures.target_features(
                result
            )
        )

        result["dataset_role"] = "inference"

        return result
