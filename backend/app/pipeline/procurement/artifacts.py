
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


class ProcurementArtifactStore(ArtifactStore):

    def publish(self, manifest):

        result = json_safe({

            **manifest,

            "artifacts":
                self.artifacts.copy(),
        })

        atomic_write_json(

            self.run_dir
            / "procurement_manifest.json",

            result,
        )

        return result


def read_procurement_manifest(
    root,
    plan_id,
):

    try:

        identifier = UUID(
            str(plan_id)
        ).hex

    except (
        ValueError,
        TypeError,
        AttributeError,
    ) as error:

        raise ValueError(
            "Invalid procurement plan identifier"
        ) from error

    path = (

        Path(root)

        / "runs"

        / identifier

        / "procurement_manifest.json"
    )

    if not path.exists():

        return None

    return json.loads(

        path.read_text(
            encoding="utf-8"
        )
    )
