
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

from app.pipeline.anomalies.contracts import (
    safe_path,
)


LATEST_MANIFEST = (
    "product_intelligence_manifest.json"
)


class ProductIntelligenceArtifactStore(
    ArtifactStore
):

    def write_frame(self, name, frame):

        frame = frame.copy(deep=True)

        for column in frame.select_dtypes(
            include=["object"]
        ).columns:

            if frame[column].map(
                lambda value: isinstance(
                    value,
                    (dict, list, tuple),
                )
            ).any():

                frame[column] = frame[
                    column
                ].map(
                    lambda value: json.dumps(
                        json_safe(value),
                        sort_keys=True,
                    )
                    if isinstance(
                        value,
                        (dict, list, tuple),
                    )
                    else value
                )

            frame[column] = frame[
                column
            ].astype("string")

        return self.write_parquet(
            name,
            frame,
        )

    def publish(
        self,
        manifest,
        latest_root=None,
    ):

        result = json_safe({

            **manifest,

            "artifacts":
                self.artifacts.copy(),
        })

        atomic_write_json(

            self.run_dir
            / LATEST_MANIFEST,

            result,
        )

        if latest_root is not None:

            destination = (

                Path(latest_root)

                / "reports"

                / LATEST_MANIFEST
            )

            destination.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            atomic_write_json(
                destination,
                result,
            )

        return result


def read_product_manifest(
    root,
    run_id=None,
):

    root = Path(root)

    if run_id is None:

        path = root / "reports" / LATEST_MANIFEST

    else:

        try:

            identifier = UUID(
                str(run_id)
            ).hex

        except (
            ValueError,
            TypeError,
            AttributeError,
        ) as error:

            raise ValueError(
                "Invalid product intelligence run ID"
            ) from error

        path = safe_path(

            root / "product_intelligence",

            f"runs/{identifier}/{LATEST_MANIFEST}",
        )

    if not path.exists():
        return None

    result = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    if not isinstance(result, dict):

        raise ValueError(
            "Invalid product intelligence manifest"
        )

    if run_id is not None:

        if result.get("run_id") != identifier:

            raise ValueError(
                "Product intelligence manifest ID mismatch"
            )

    return result
