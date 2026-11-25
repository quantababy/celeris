
from pathlib import Path

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.features.contracts import (
    prepare_history,
)

from app.pipeline.features.history import (
    HistoryFeatureEngine,
)

from app.pipeline.features.lifecycle import (
    LifecycleFeatures,
)

from app.pipeline.features.hierarchy import (
    HierarchyFeatures,
)

from app.pipeline.features.coldstart import (
    ColdStartFeatures,
)

from app.pipeline.features.origins import (
    OriginBuilder,
)

from app.pipeline.features.leakage import (
    LeakageValidator,
)


class AdvancedFeatureBuilder:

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

        self.history = HistoryFeatureEngine(
            config=config
        )

        self.lifecycle = LifecycleFeatures(
            **config.get("lifecycle", {})
        )

        self.hierarchy = HierarchyFeatures(
            **config.get("hierarchy", {})
        )

        self.coldstart = ColdStartFeatures(
            **config.get("coldstart", {})
        )

        horizon = config.get(
            "forecast", {}
        ).get("horizon", 19)

        self.origins = OriginBuilder(
            horizon=horizon,
            **config.get("origins", {}),
        )

        self.validator = LeakageValidator(
            horizon=horizon
        )

        self.availability = dict(
            config.get("availability", {})
        )

        self.delay = self.availability.pop(
            "publication_delay_months", 0
        )

    @staticmethod
    def month(value):

        return (
            pd.Timestamp(value)
            .to_period("M")
            .to_timestamp()
        )

    def prepare_source(
        self,
        history: pd.DataFrame,
        cutoff,
        forecast_keys=None,
    ) -> pd.DataFrame:

        cutoff = self.month(cutoff)

        source = history.copy()

        source["Date"] = pd.to_datetime(
            source["Date"],
            errors="raise",
        ).dt.to_period("M").dt.to_timestamp()

        source = source.loc[
            source["Date"].le(cutoff)
        ].copy()

        if source.empty and forecast_keys is None:

            raise ValueError(
                "No demand history available"
            )

        if forecast_keys is None:
            return source

        # Add an unknown cutoff observation for series
        # that have no snapshot at the final origin.
        pairs = forecast_keys[
            ["SKU_ID", "Region"]
        ].drop_duplicates().copy()

        for column in ("SKU_ID", "Region"):

            pairs[column] = (
                pairs[column].astype("string")
            )

            source[column] = (
                source[column].astype("string")
            )

        existing = source.loc[
            source["Date"].eq(cutoff),
            ["SKU_ID", "Region"],
        ]

        missing = pairs.merge(
            existing,
            on=["SKU_ID", "Region"],
            how="left",
            indicator=True,
        )

        missing = missing.loc[
            missing["_merge"].eq("left_only"),
            ["SKU_ID", "Region"],
        ].copy()

        if not missing.empty:

            missing["Date"] = cutoff

            missing["Demand_Unconstrained"] = (
                float("nan")
            )

            missing["row_status"] = "unknown"

            missing["demand_method"] = (
                "unknown"
            )

            source = pd.concat(
                [source, missing],
                ignore_index=True,
            )

        return source

    def snapshots(
        self,
        history: pd.DataFrame,
        master: pd.DataFrame,
        cutoff,
        forecast_keys=None,
    ) -> pd.DataFrame:

        source = self.prepare_source(
            history,
            cutoff,
            forecast_keys,
        )

        result = self.history.run(
            source,
            as_of=cutoff,
        )

        result = self.lifecycle.transform(
            result,
            master,
        )

        result = self.hierarchy.transform(
            result
        )

        result = self.coldstart.transform(
            result
        )

        return result

    def training(
        self,
        history: pd.DataFrame,
        master: pd.DataFrame,
        as_of,
    ) -> pd.DataFrame:

        cutoff = self.month(as_of)

        snapshots = self.snapshots(
            history,
            master,
            cutoff,
        )

        source = self.prepare_source(
            history,
            cutoff,
        )

        targets = prepare_history(
            source,
            **self.availability,
        )

        result = self.origins.training(
            snapshots,
            targets,
            as_of=cutoff,
            label_delay_months=self.delay,
        )

        self.validator.validate(
            result,
            training_as_of=cutoff,
        )

        return result

    def inference(
        self,
        history: pd.DataFrame,
        master: pd.DataFrame,
        forecast_keys: pd.DataFrame,
        origin,
    ) -> pd.DataFrame:

        keys = forecast_keys.copy()

        for column in (
            "SKU_ID",
            "Region",
        ):

            keys[column] = (
                keys[column].astype("string")
            )

        snapshots = self.snapshots(
            history,
            master,
            origin,
            forecast_keys=keys,
        )

        result = self.origins.inference(
            snapshots,
            keys,
            origin,
        )

        self.validator.validate(result)

        return result

    def model_matrix(
        self,
        frame: pd.DataFrame,
    ) -> pd.DataFrame:

        return self.validator.model_matrix(
            frame
        )
