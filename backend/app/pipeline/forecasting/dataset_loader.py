
import json
from pathlib import Path

import duckdb
import pandas as pd

from app.core.config import settings

from app.pipeline.features.artifacts import (
    read_feature_manifest,
)

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    month_start,
)


class BacktestDatasetLoader:

    def __init__(
        self,
        root=None,
        config=None,
    ):

        self.root = Path(
            root or settings.OUTPUT_DIR
        )

        self.config = config or {}

        memory = self.config.get(
            "memory", {}
        )

        self.maximum_rows = memory.get(
            "maximum_training_rows",
            2000000,
        )

        self.maximum_bytes = memory.get(
            "maximum_materialized_bytes",
            2147483648,
        )

        self.memory_limit = memory.get(
            "duckdb_memory_limit",
            "4GB",
        )

        self.threads = memory.get(
            "duckdb_threads",
            4,
        )

        if min(
            self.maximum_rows,
            self.maximum_bytes,
            self.threads,
        ) < 1:

            raise ValueError(
                "Invalid backtesting memory limits"
            )

        self.manifest = read_feature_manifest(
            self.root
        )

        if self.manifest is None:

            raise ValueError(
                "WS3 feature manifest unavailable"
            )

        if self.manifest["status"] not in {
            "completed",
            "completed_provisional",
        }:

            raise ValueError(
                "WS3 artifacts are not usable"
            )

        self.provisional = not self.manifest.get(
            "ready_for_training",
            False,
        )

        if (
            self.provisional

            and not self.config.get(
                "allow_provisional_experiments",
                False,
            )
        ):

            raise ValueError(
                "Provisional WS3 training is disabled"
            )

    def artifact(self, name):

        metadata = self.manifest[
            "artifacts"
        ].get(name)

        if metadata is None:

            raise FileNotFoundError(
                f"Missing WS3 artifact: {name}"
            )

        path = safe_path(
            self.root,
            metadata["path"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        return path

    def registry(self):

        path = self.artifact(
            "features/feature_registry.json"
        )

        return json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )

    def partitions(self):

        names = sorted(

            name

            for name in self.manifest[
                "artifacts"
            ]

            if name.startswith(
                "features/origin_features/"
            )

            and name.endswith(".parquet")

        )

        if not names:

            raise ValueError(
                "Training partitions unavailable"
            )

        return [
            str(self.artifact(name))
            for name in names
        ]

    @staticmethod
    def quote_identifier(value):

        return (
            '"'
            + str(value).replace('"', '""')
            + '"'
        )

    def training(
        self,
        as_of,
        registry=None,
    ):

        cutoff = month_start(as_of)

        if registry is None:

            registry = self.registry()

        names = [
            item["name"]

            for item in registry[
                "features"
            ]
        ]

        columns = list(
            dict.fromkeys([
                *FORECAST_KEYS,
                "history_cutoff",
                "Target",
                "Target_Available_Date",
                *names,
            ])
        )

        projection = ", ".join(
            self.quote_identifier(column)
            for column in columns
        )

        paths = self.partitions()

        condition = """
            WHERE
                Target_Available_Date <= ?
                AND Origin < ?
                AND Target_Date <= ?
                AND Target IS NOT NULL
        """

        params = [
            paths,
            cutoff,
            cutoff,
            cutoff,
        ]

        with duckdb.connect(
            ":memory:",
            config={
                "memory_limit": self.memory_limit,
                "threads": str(self.threads),
            },
        ) as db:

            count = db.execute(
                f"""
                SELECT COUNT(*)
                FROM read_parquet(?)
                {condition}
                """,
                params,
            ).fetchone()[0]

            if count == 0:

                raise ValueError(
                    "No eligible training records"
                )

            if count > self.maximum_rows:

                raise MemoryError(
                    f"Training rows {count} exceed "
                    f"limit {self.maximum_rows}"
                )

            # Conservative preliminary estimate.
            # Object/string overhead can be larger.
            estimated_bytes = (
                count * len(columns) * 8
            )

            if estimated_bytes > self.maximum_bytes:

                raise MemoryError(
                    "Estimated training allocation "
                    "exceeds materialization limit"
                )

            frame = db.execute(
                f"""
                SELECT {projection}
                FROM read_parquet(?)
                {condition}
                ORDER BY
                    Origin,
                    Target_Date,
                    SKU_ID,
                    Region,
                    Horizon
                """,
                params,
            ).df()

        actual_bytes = int(
            frame.memory_usage(
                index=True,
                deep=True,
            ).sum()
        )

        if actual_bytes > self.maximum_bytes:

            raise MemoryError(
                "Training DataFrame exceeds "
                "configured materialization limit"
            )

        if len(frame) != count:

            raise ValueError(
                "Training row accounting mismatch"
            )

        if frame.duplicated(
            FORECAST_KEYS
        ).any():

            raise ValueError(
                "Duplicate training records"
            )

        return frame

    def fold(self, origin):

        origin = month_start(origin)

        name = origin.strftime(
            "%Y-%m"
        )

        prefix = (
            f"features/backtests/{name}"
        )

        inference = pd.read_parquet(
            self.artifact(
                f"{prefix}/inference.parquet"
            )
        )

        labels = pd.read_parquet(
            self.artifact(
                f"{prefix}/labels.parquet"
            )
        )

        for frame in (
            inference,
            labels,
        ):

            if not pd.to_datetime(
                frame["Origin"]
            ).eq(origin).all():

                raise ValueError(
                    "Backtest origin mismatch"
                )

        return inference, labels
