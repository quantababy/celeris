
import json

from pathlib import Path
from uuid import UUID

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.ingestion.runner import (
    atomic_write_json,
)

from app.pipeline.forecasting.artifacts import (
    json_safe,
)


class ScenarioArtifactStore(ArtifactStore):

    def write_frame(
        self,
        name,
        frame,
    ):

        result = frame.copy()

        if "Applied_Shocks" in result:

            result["Applied_Shocks"] = (
                result["Applied_Shocks"]
                .map(json.dumps)
                .astype("string")
            )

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
            / "scenario_manifest.json",
            result,
        )

        return result


def read_scenario_manifest(
    root,
    scenario_id,
):

    try:

        identifier = UUID(
            str(scenario_id)
        ).hex

    except (
        ValueError,
        TypeError,
        AttributeError,
    ) as error:

        raise ValueError(
            "Invalid scenario identifier"
        ) from error

    path = (
        Path(root)
        / "runs"
        / identifier
        / "scenario_manifest.json"
    )

    if not path.exists():

        return None

    return json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )
