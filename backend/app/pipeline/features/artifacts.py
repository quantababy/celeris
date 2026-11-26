
import json
from pathlib import Path

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.ingestion.runner import (
    atomic_write_json,
)


class FeatureArtifactStore(ArtifactStore):

    def publish(self, manifest):

        result = {
            **manifest,
            "artifacts": self.artifacts.copy(),
        }

        atomic_write_json(
            self.run_dir / "feature_manifest.json",
            result,
        )

        atomic_write_json(
            self.root
            / "reports"
            / "feature_manifest.json",
            result,
        )

        return result


def read_feature_manifest(root: Path):

    path = (
        Path(root)
        / "reports"
        / "feature_manifest.json"
    )

    if not path.exists():
        return None

    with path.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)
