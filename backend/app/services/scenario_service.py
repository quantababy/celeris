
import json

from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4

import duckdb
import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.forecasting.artifacts import (
    read_forecast_manifest,
    json_safe,
)

from app.pipeline.forecasting.runner import (
    verify_lineage,
)

from app.services.analytics_service import (
    AnalyticsService,
)

from app.pipeline.simulation.contracts import (
    ScenarioRequest,
)

from app.pipeline.simulation.engine import (
    ScenarioEngine,
)

from app.pipeline.simulation.artifacts import (
    ScenarioArtifactStore,
    read_scenario_manifest,
)


BASELINE_ARTIFACT = (
    "forecasts/forecast_p10_p50_p90.parquet"
)


class ScenarioUnavailable(ValueError):
    pass


class ScenarioService:

    def __init__(
        self,
        root=None,
        config_path=None,
    ):

        self.root = Path(
            root or settings.OUTPUT_DIR
        )

        self.scenario_root = (
            self.root / "scenarios"
        )

        self.config_path = Path(
            config_path
            or settings.BASE_DIR
            / "config"
            / "simulation.yaml"
        )

        self.lock = Lock()

    def baseline(self, run_id=None):

        manifests = AnalyticsService(
            self.root
        ).manifests()

        forecast = manifests[
            "forecasting"
        ]

        if (
            not forecast

            or forecast.get("status")
            not in {
                "completed",
                "completed_provisional",
            }
        ):

            raise ScenarioUnavailable(
                "Usable baseline forecast required"
            )

        if (
            run_id is not None

            and forecast["run_id"] != run_id
        ):

            raise ScenarioUnavailable(
                "Baseline run changed; refresh scenario"
            )

        try:

            verify_lineage(
                manifests["cleaning"],
                manifests["anomalies"],
                manifests["features"],
                manifests["backtesting"],
            )

        except ValueError as error:

            raise ScenarioUnavailable(
                str(error)
            ) from error

        for stage in [
            "cleaning",
            "anomalies",
            "features",
            "backtesting",
        ]:

            expected = manifests[
                stage
            ]["run_id"]

            actual = forecast.get(
                "upstream_runs", {}
            ).get(stage)

            if expected != actual:

                raise ScenarioUnavailable(
                    "Baseline forecast lineage mismatch"
                )

        metadata = forecast.get(
            "artifacts", {}
        ).get(BASELINE_ARTIFACT)

        if metadata is None:

            raise ScenarioUnavailable(
                "Baseline artifact unavailable"
            )

        path = safe_path(
            self.root,
            metadata["path"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        return (
            forecast,
            path,
            metadata,
        )

    def dimensions(self):

        manifest, path, _ = self.baseline()

        dimensions = {}

        with duckdb.connect(
            ":memory:"
        ) as db:

            for column in [
                "SKU_ID",
                "Region",
                "Product_Family",
            ]:

                dimensions[column] = [
                    row[0]

                    for row in db.execute(
                        f"""
                        SELECT DISTINCT "{column}"
                        FROM read_parquet(?)
                        WHERE "{column}" IS NOT NULL
                        ORDER BY "{column}"
                        """,

                        [str(path)],
                    ).fetchall()
                ]

            start, end = db.execute(
                """
                SELECT
                    MIN(Target_Date),
                    MAX(Target_Date)
                FROM read_parquet(?)
                """,

                [str(path)],
            ).fetchone()

        return {
            "run_id": manifest["run_id"],

            "provisional": not manifest.get(
                "ready_for_production", False
            ),

            "start": (
                str(start.date())
                if start is not None
                else None
            ),

            "end": (
                str(end.date())
                if end is not None
                else None
            ),

            **dimensions,
        }

    def run(self, request):

        if not isinstance(
            request,
            ScenarioRequest,
        ):

            request = ScenarioRequest.model_validate(
                request
            )

        if not self.lock.acquire(
            blocking=False
        ):

            raise RuntimeError(
                "Scenario execution already running"
            )

        try:

            return self.execute(request)

        finally:

            self.lock.release()

    def execute(self, request):

        started = datetime.now(
            timezone.utc
        )

        identifier = uuid4().hex

        manifest, path, metadata = self.baseline(
            request.baseline_run_id
        )

        config_hash = fingerprint_file(
            self.config_path
        )

        config = yaml.safe_load(
            self.config_path.read_text(
                encoding="utf-8"
            )
        )

        provisional = not manifest.get(
            "ready_for_production", False
        )

        if provisional and not (
            request.allow_provisional

            and config.get(
                "execution", {}
            ).get(
                "allow_provisional_baseline",
                False,
            )
        ):

            raise ScenarioUnavailable(
                "Explicit provisional baseline "
                "authorization required"
            )

        # Check size before materializing.
        maximum = config.get(
            "limits", {}
        ).get(
            "maximum_forecast_rows",
            100000,
        )

        with duckdb.connect(
            ":memory:"
        ) as db:

            count = db.execute(
                """
                SELECT COUNT(*)
                FROM read_parquet(?)
                """,

                [str(path)],
            ).fetchone()[0]

        if count > maximum:

            raise ValueError(
                "Baseline exceeds scenario row limit"
            )

        baseline = pd.read_parquet(path)

        verify_fingerprint(
            path,
            metadata,
        )

        output = ScenarioEngine(
            config=config
        ).run(
            baseline,
            request,
        )

        verify_fingerprint(
            path,
            metadata,
        )

        verify_fingerprint(
            self.config_path,
            config_hash,
        )

        # Revalidate all upstream lineage.
        current, current_path, current_meta = (
            self.baseline(
                request.baseline_run_id
            )
        )

        if (
            current["run_id"] != manifest["run_id"]

            or current_path != path

            or current_meta["sha256"]
            != metadata["sha256"]
        ):

            raise ScenarioUnavailable(
                "Baseline changed during execution"
            )

        store = ScenarioArtifactStore(
            self.scenario_root,
            identifier,
        )

        definition = request.model_dump(
            mode="json"
        )

        store.write_json(
            "scenario_definition.json",
            definition,
        )

        for name in [
            "records",
            "monthly",
            "families",
            "regions",
            "series",
            "sensitivity",
        ]:

            store.write_frame(
                f"{name}.parquet",
                output[name],
            )

        summary = json_safe(
            output["summary"]
        )

        store.write_json(
            "summary.json",
            summary,
        )

        finished = datetime.now(
            timezone.utc
        )

        return store.publish({
            "scenario_id": identifier,

            "name": request.name,

            "status": "completed",

            "method": "planner_assumption",

            "baseline_run_id":
                manifest["run_id"],

            "baseline_sha256":
                metadata["sha256"],

            "baseline_provisional":
                provisional,

            "configuration_fingerprint":
                config_hash,

            "started_at":
                started.isoformat(),

            "finished_at":
                finished.isoformat(),

            "duration_seconds": round(
                (finished - started)
                .total_seconds(),
                4,
            ),

            "production_ready": False,

            "definition": definition,

            "summary": summary,

            "shock_reports":
                output["shock_reports"],

            "warnings": [
                "Planner assumptions, not causal estimates",
                "Scenario intervals are not recalibrated",
                "Not an official production forecast",
            ],
        })

    def get(self, scenario_id):

        manifest = read_scenario_manifest(
            self.scenario_root,
            scenario_id,
        )

        if manifest is None:

            raise FileNotFoundError(
                "Scenario unavailable"
            )

        current = read_forecast_manifest(
            self.root
        )

        return {
            **manifest,

            "baseline_is_latest": bool(

                current

                and current.get("run_id")
                == manifest["baseline_run_id"]
            ),
        }

    def results(
        self,
        scenario_id,
        report="monthly",
        limit=100,
        offset=0,
    ):

        allowed = {
            "records",
            "monthly",
            "families",
            "regions",
            "series",
            "sensitivity",
            "candidate_comparison",
        }

        if report not in allowed:

            raise ValueError(
                "Invalid scenario report"
            )

        if (
            not 1 <= limit <= 500
            or offset < 0
        ):

            raise ValueError(
                "Invalid scenario pagination"
            )

        manifest = self.get(
            scenario_id
        )

        metadata = manifest.get(
            "artifacts", {}
        ).get(
            f"{report}.parquet"
        )

        if metadata is None:

            raise FileNotFoundError(
                "Scenario report unavailable"
            )

        path = safe_path(
            self.scenario_root,
            metadata["path"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        ordering = {
            "records":
                "Target_Date, SKU_ID, Region",

            "monthly":
                "Target_Date",

            "families":
                "Product_Family",

            "regions":
                "Region",

            "series":
                "SKU_ID, Region",

            "sensitivity":
                "absolute_impact_units DESC NULLS LAST, shock_id",
            "candidate_comparison":
                "Target_Date, SKU_ID, Region, Model",

        }[report]

        with duckdb.connect(
            ":memory:"
        ) as db:

            total = db.execute(
                """
                SELECT COUNT(*)
                FROM read_parquet(?)
                """,

                [str(path)],
            ).fetchone()[0]

            frame = db.execute(
                f"""
                SELECT *
                FROM read_parquet(?)
                ORDER BY {ordering}
                LIMIT ? OFFSET ?
                """,

                [
                    str(path),
                    limit,
                    offset,
                ],
            ).df()

        return {
            "scenario_id":
                manifest["scenario_id"],

            "report": report,

            "total": total,

            "limit": limit,

            "offset": offset,

            "items": json.loads(
                frame.to_json(
                    orient="records",
                    date_format="iso",
                )
            ),
        }


scenario_service = ScenarioService()
