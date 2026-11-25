import json
from pathlib import Path

import pandas as pd

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.ingestion.runner import (
    atomic_write_json,
)


JSON_COLUMNS = {
    "event_ids",
    "supported_event_ids",
    "event_evidence",
    "evidence_codes",
    "final_evidence_codes",
}


def anomaly_parquet_safe(
    frame: pd.DataFrame,
) -> pd.DataFrame:

    result = frame.copy()

    for column in result.columns:

        if column in JSON_COLUMNS:

            result[column] = result[
                column
            ].map(
                lambda value: json.dumps(
                    value.tolist()
                    if hasattr(value, "tolist")
                    else value,
                    ensure_ascii=False,
                    default=str,
                )
            ).astype("string")

        elif pd.api.types.is_object_dtype(
            result[column].dtype
        ):

            result[column] = (
                result[column].astype("string")
            )

    return result


class AnomalyArtifactStore(ArtifactStore):

    def write_frame(
        self,
        name: str,
        frame: pd.DataFrame,
    ) -> dict:

        return self.write_parquet(
            name,
            anomaly_parquet_safe(frame),
        )

    def publish(
        self,
        manifest: dict,
    ) -> dict:

        manifest = {
            **manifest,
            "artifacts": self.artifacts.copy(),
        }

        atomic_write_json(
            self.run_dir
            / "anomaly_manifest.json",
            manifest,
        )

        atomic_write_json(
            self.root
            / "reports"
            / "anomaly_manifest.json",
            manifest,
        )

        return manifest


def read_anomaly_manifest(
    root: Path,
) -> dict | None:

    path = (
        Path(root)
        / "reports"
        / "anomaly_manifest.json"
    )

    if not path.exists():
        return None

    with path.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)