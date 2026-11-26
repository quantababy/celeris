
import json

from threading import Lock

import duckdb

from app.core.config import settings

from app.pipeline.features.runner import (
    FeatureRunner,
)

from app.pipeline.features.artifacts import (
    read_feature_manifest,
)

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)


class FeatureUnavailableError(RuntimeError):
    pass


class FeatureBusyError(RuntimeError):
    pass


class FeatureService:

    def __init__(self):

        self.root = settings.OUTPUT_DIR

        self.lock = Lock()

    def latest(self):

        return read_feature_manifest(
            self.root
        )

    def run(self):

        if not self.lock.acquire(
            blocking=False
        ):

            raise FeatureBusyError(
                "Feature pipeline already running"
            )

        try:

            return FeatureRunner(
                output_dir=self.root
            ).run()

        finally:

            self.lock.release()

    def artifact(
        self,
        name,
        run_id=None,
    ):

        manifest = self.latest()

        if (
            manifest is None
            or manifest["status"] not in {
                "completed",
                "completed_provisional",
            }
        ):

            raise FeatureUnavailableError(
                "No usable WS3 artifacts"
            )

        if (
            run_id is not None
            and run_id != manifest["run_id"]
        ):

            raise FeatureUnavailableError(
                "Feature run changed; refresh dashboard"
            )

        metadata = manifest.get(
            "artifacts", {}
        ).get(name)

        if metadata is None:

            raise FeatureUnavailableError(
                f"Artifact unavailable: {name}"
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

    def registry(self, run_id=None):

        path = self.artifact(
            "features/feature_registry.json",
            run_id,
        )

        with path.open(
            encoding="utf-8"
        ) as file:

            return json.load(file)

    def driver_origins(self, run_id=None):

        path = self.artifact(
            "reports/macro_driver_report.parquet",
            run_id,
        )

        with duckdb.connect(":memory:") as db:

            rows = db.execute(
                """
                SELECT DISTINCT Origin
                FROM read_parquet(?)
                ORDER BY Origin DESC
                """,
                [str(path)],
            ).fetchall()

        return [
            str(row[0])[:10]
            for row in rows
            if row[0] is not None
        ]

    def drivers(
        self,
        origin=None,
        indicator=None,
        selected_only=False,
        run_id=None,
    ):

        path = self.artifact(
            "reports/macro_driver_report.parquet",
            run_id,
        )

        conditions = []
        params = [str(path)]

        if origin is not None:

            conditions.append(
                '"Origin" = CAST(? AS DATE)'
            )

            params.append(origin)

        else:

            conditions.append(
                '"Origin" = ('
                'SELECT MAX("Origin") '
                'FROM read_parquet(?))'
            )

            params.append(str(path))

        if indicator:

            conditions.append(
                '"Indicator" = ?'
            )

            params.append(indicator)

        if selected_only:

            conditions.append(
                'CAST("Selected" AS BOOLEAN) = TRUE'
            )

        where = (
            " WHERE " + " AND ".join(conditions)
        )

        with duckdb.connect(":memory:") as db:

            frame = db.execute(
                f"""
                SELECT *
                FROM read_parquet(?)
                {where}
                ORDER BY
                    Absolute_Correlation DESC NULLS LAST,
                    Indicator,
                    Lag
                """,
                params,
            ).df()

        return json.loads(
            frame.to_json(
                orient="records",
                date_format="iso",
            )
        )


feature_service = FeatureService()
