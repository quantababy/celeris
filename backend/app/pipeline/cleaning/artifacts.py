
import json
from pathlib import Path

import pandas as pd

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.ingestion.runner import (
    atomic_write_json,
)


class ArtifactStore:

    def __init__(
        self,
        root: Path,
        run_id: str,
    ):

        self.root = Path(root)

        self.run_id = run_id

        self.run_dir = (
            self.root / "runs" / run_id
        )

        self.run_dir.mkdir(
            parents=True,
            exist_ok=False,
        )

        self.artifacts = {}

    def resolve(
        self,
        name: str,
    ) -> Path:

        relative = Path(name)

        if (
            relative.is_absolute()
            or ".." in relative.parts
        ):

            raise ValueError(
                "Invalid artifact path"
            )

        path = self.run_dir / relative

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        return path

    def register(
        self,
        name: str,
        path: Path,
        rows: int | None = None,
    ) -> dict:

        metadata = fingerprint_file(path)

        metadata["path"] = (
            path.relative_to(self.root)
            .as_posix()
        )

        metadata["rows"] = rows

        self.artifacts[name] = metadata

        return metadata

    def write_parquet(
        self,
        name: str,
        dataframe: pd.DataFrame,
    ) -> dict:

        path = self.resolve(name)

        dataframe.to_parquet(
            path,
            index=False,
        )

        return self.register(
            name,
            path,
            rows=len(dataframe),
        )

    def write_json(
        self,
        name: str,
        payload: dict,
    ) -> dict:

        path = self.resolve(name)

        atomic_write_json(
            path,
            payload,
        )

        return self.register(
            name,
            path,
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
            self.run_dir / "cleaning_manifest.json",
            manifest,
        )

        atomic_write_json(
            self.root
            / "reports"
            / "cleaning_manifest.json",
            manifest,
        )

        return manifest


def read_latest_manifest(
    root: Path,
) -> dict | None:

    path = (
        Path(root)
        / "reports"
        / "cleaning_manifest.json"
    )

    if not path.exists():
        return None

    with path.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)
