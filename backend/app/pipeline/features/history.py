
from pathlib import Path

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.features.contracts import (
    prepare_history,
    dense_history,
    KEYS,
)

from app.pipeline.features.calendar import (
    CalendarFeatures,
)

from app.pipeline.features.lags import (
    LagFeatures,
)

from app.pipeline.features.rolling import (
    RollingFeatures,
)

from app.pipeline.features.intermittency import (
    IntermittencyFeatures,
)


class HistoryFeatureEngine:

    def __init__(
        self,
        config: dict | None = None,
        config_path: Path | None = None,
    ):

        if config is None:

            path = (
                config_path
                or settings.BASE_DIR
                / "config"
                / "features.yaml"
            )

            with path.open(
                encoding="utf-8"
            ) as file:

                config = yaml.safe_load(file)

        self.config = config

        self.availability = dict(
            config.get("availability", {})
        )

        self.delay = self.availability.pop(
            "publication_delay_months",
            0,
        )

        if (
            not isinstance(self.delay, int)
            or self.delay < 0
        ):

            raise ValueError(
                "Publication delay must be a nonnegative integer"
            )

        self.calendar = CalendarFeatures()

        self.lags = LagFeatures(
            **config.get("lags", {}),
            publication_delay_months=self.delay,
        )

        self.rolling = RollingFeatures(
            **config.get("rolling", {}),
            publication_delay_months=self.delay,
        )

        self.intermittency = IntermittencyFeatures(
            **config.get("intermittency", {}),
            publication_delay_months=self.delay,
        )

    def run(
        self,
        dataframe: pd.DataFrame,
        as_of: str | pd.Timestamp | None = None,
    ) -> pd.DataFrame:

        if dataframe.empty:

            raise ValueError(
                "Cannot build features from empty history"
            )

        source = dataframe.copy(deep=True)

        source["Date"] = pd.to_datetime(
            source["Date"],
            errors="raise",
        ).dt.to_period("M").dt.to_timestamp()

        if as_of is not None:

            cutoff = (
                pd.Timestamp(as_of)
                .to_period("M")
                .to_timestamp()
            )

            source = source.loc[
                source["Date"] <= cutoff
            ].copy()

        if source.empty:

            raise ValueError(
                "No historical records available at cutoff"
            )

        prepared = prepare_history(
            source,
            **self.availability,
        )

        prepared = dense_history(
            prepared
        )

        # Explicitly allow only the historical
        # inputs needed by the feature transformers.
        # Do not carry retrospective anomaly scores,
        # lifecycle labels or future-facing metadata.
        history = prepared[
            KEYS + ["history_demand"]
        ].copy()

        original_columns = set(
            history.columns
        )

        history = self.calendar.transform(
            history,
            prefix="origin_",
        )

        history = self.lags.transform(
            history
        )

        history = self.rolling.transform(
            history
        )

        history = self.intermittency.transform(
            history
        )

        feature_columns = [
            column
            for column in history.columns
            if column not in original_columns
        ]

        result = history[
            KEYS + feature_columns
        ].copy()

        result = result.rename(
            columns={"Date": "Origin"}
        )

        result["history_cutoff"] = (
            result["Origin"].dt.to_period("M")
            - self.delay
        ).dt.to_timestamp()

        if result.duplicated(
            ["Origin", "SKU_ID", "Region"]
        ).any():

            raise AssertionError(
                "Duplicate historical feature keys"
            )

        return result

    @staticmethod
    def feature_columns(
        frame: pd.DataFrame,
    ) -> list[str]:

        metadata = {
            "Origin",
            "SKU_ID",
            "Region",
            "history_cutoff",
        }

        return [
            column
            for column in frame.columns
            if column not in metadata
        ]

    @staticmethod
    def summary(
        frame: pd.DataFrame,
    ) -> dict:

        features = (
            HistoryFeatureEngine.feature_columns(
                frame
            )
        )

        return {
            "rows": len(frame),

            "feature_count": len(features),

            "series_count": len(
                frame[
                    ["SKU_ID", "Region"]
                ].drop_duplicates()
            ),

            "origin_start": str(
                frame["Origin"].min().date()
            ) if len(frame) else None,

            "origin_end": str(
                frame["Origin"].max().date()
            ) if len(frame) else None,

            "feature_columns": features,

            "demand_class_distribution": {
                str(key): int(value)
                for key, value in frame[
                    "demand_class"
                ].value_counts().items()
            },

            "missing_feature_values": {
                column: int(
                    frame[column].isna().sum()
                )
                for column in features
            },
        }
