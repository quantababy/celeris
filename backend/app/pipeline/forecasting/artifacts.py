
import json
from pathlib import Path

import pandas as pd

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.ingestion.runner import (
    atomic_write_json,
)


def read_forecast_manifest(root):

    path = (
        Path(root)
        / "reports"
        / "forecast_manifest.json"
    )

    if not path.exists():
        return None

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def read_backtest_manifest(root):

    path = (
        Path(root)
        / "reports"
        / "backtest_manifest.json"
    )

    if not path.exists():
        return None

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def json_safe(value):

    if isinstance(value, pd.DataFrame):

        return json.loads(
            value.to_json(
                orient="records",
                date_format="iso",
            )
        )

    return json.loads(
        pd.Series(
            [value],
            dtype=object,
        ).to_json(
            orient="values",
            date_format="iso",
        )
    )[0]


class ForecastArtifactStore(ArtifactStore):

    def write_frame(self, name, frame):

        result = frame.copy()

        for column in result.columns:

            if pd.api.types.is_object_dtype(
                result[column].dtype
            ):

                result[column] = result[
                    column
                ].map(
                    lambda value: json.dumps(
                        value,
                        default=str,
                    )
                    if isinstance(
                        value,
                        (dict, list, tuple),
                    )
                    else value
                ).astype("string")

        return self.write_parquet(
            name,
            result,
        )

    def publish(self, manifest):

        result = json_safe({
            **manifest,

            "artifacts":
                self.artifacts.copy(),
        })

        atomic_write_json(
            self.run_dir
            / "forecast_manifest.json",
            result,
        )

        atomic_write_json(
            self.root
            / "reports"
            / "forecast_manifest.json",
            result,
        )

        return result
