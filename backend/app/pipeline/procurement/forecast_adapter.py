
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)

from app.services.scenario_service import (
    ScenarioService,
    ScenarioUnavailable,
    BASELINE_ARTIFACT,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    prepare_forecast_keys,
)


class ProcurementUnavailable(ValueError):
    pass


class ProcurementForecastAdapter:

    def __init__(
        self,
        root,
        config=None,
    ):

        self.root = Path(root)

        self.config = config or {}

        self.scenarios = ScenarioService(
            self.root
        )

    def read_frame(
        self,
        root,
        manifest,
        name,
    ):

        metadata = manifest.get(
            "artifacts", {}
        ).get(name)

        if metadata is None:

            raise ProcurementUnavailable(
                f"Demand artifact unavailable: {name}"
            )

        path = safe_path(
            root,
            metadata["path"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        maximum = self.config.get(
            "limits", {}
        ).get(
            "maximum_forecast_rows",
            100000,
        )

        with duckdb.connect(
            ":memory:"
        ) as db:

            count = db.execute(

                "SELECT COUNT(*) FROM read_parquet(?)",

                [str(path)],

            ).fetchone()[0]

        if count > maximum:

            raise ValueError(
                "Forecast row limit exceeded"
            )

        frame = pd.read_parquet(
            path
        )

        verify_fingerprint(
            path,
            metadata,
        )

        return frame, metadata

    @staticmethod
    def prepare(frame, demand_column):

        if demand_column not in frame:

            raise ValueError(
                "Forecast demand column missing"
            )

        frame = prepare_forecast_keys(
            frame
        ).copy()

        if frame.empty:

            raise ProcurementUnavailable(
                "Empty demand forecast"
            )

        if frame["Origin"].nunique() != 1:

            raise ValueError(
                "Multiple forecast origins"
            )

        demand = pd.to_numeric(

            frame[demand_column],

            errors="raise",
        )

        values = demand.to_numpy(

            dtype=float,

            na_value=np.nan,
        )

        if (
            np.isinf(values).any()

            or (values < 0).any()
        ):

            raise ValueError(
                "Invalid procurement forecast demand"
            )

        result = frame[
            FORECAST_KEYS
        ].copy()

        result["Point_Forecast"] = demand

        return result.sort_values(

            FORECAST_KEYS

        ).reset_index(drop=True)

    def load(
        self,
        source,
        allow_provisional=False,
    ):

        planning = self.config.get(
            "planning", {}
        )

        switches = {

            "baseline":
                "allow_baseline_forecasts",

            "direct_scenario":
                "allow_direct_scenarios",

            "macro_scenario":
                "allow_macro_scenarios",
        }

        if not planning.get(
            switches[source.kind],
            True,
        ):

            raise ProcurementUnavailable(
                "Selected demand source disabled"
            )

        try:

            manifest, _, metadata = (
                self.scenarios.baseline(
                    source.baseline_run_id
                )
            )

        except ScenarioUnavailable as error:

            raise ProcurementUnavailable(
                str(error)
            ) from error

        provisional = not manifest.get(
            "ready_for_production",
            False,
        )

        if provisional and not (

            allow_provisional

            and self.config.get(
                "release", {}
            ).get(
                "allow_provisional_forecasts",
                False,
            )
        ):

            raise ProcurementUnavailable(
                "Explicit provisional forecast "
                "authorization required"
            )

        raw, _ = self.read_frame(

            self.root,

            manifest,

            BASELINE_ARTIFACT,
        )

        baseline = self.prepare(

            raw,

            "Point_Forecast",
        )

        selected = baseline.copy(
            deep=True
        )

        scenario_manifest = None

        selected_fingerprint = metadata

        if source.kind != "baseline":

            scenario_manifest = (
                self.scenarios.get(
                    source.scenario_id
                )
            )

            if scenario_manifest.get(
                "status"
            ) != "completed":

                raise ProcurementUnavailable(
                    "Incomplete scenario"
                )

            if scenario_manifest[
                "baseline_run_id"
            ] != manifest["run_id"]:

                raise ProcurementUnavailable(
                    "Scenario baseline lineage mismatch"
                )

            if scenario_manifest[
                "baseline_sha256"
            ] != metadata["sha256"]:

                raise ProcurementUnavailable(
                    "Scenario baseline fingerprint mismatch"
                )

            expected_method = (

                "planner_assumption"

                if source.kind == "direct_scenario"

                else "frozen_model_delta"
            )

            if scenario_manifest.get(
                "method"
            ) != expected_method:

                raise ValueError(
                    "Scenario method mismatch"
                )

            records, selected_fingerprint = (
                self.read_frame(

                    self.root / "scenarios",

                    scenario_manifest,

                    "records.parquet",
                )
            )

            selected = self.prepare(

                records,

                "Scenario_Units",
            )

            pd.testing.assert_frame_equal(

                baseline[FORECAST_KEYS],

                selected[FORECAST_KEYS],

                check_dtype=False,
            )

            recorded_baseline = self.prepare(

                records,

                "Baseline_Units",
            )

            expected = baseline[
                "Point_Forecast"
            ].to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            actual = recorded_baseline[
                "Point_Forecast"
            ].to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            if not np.allclose(

                expected,

                actual,

                atol=1e-6,

                rtol=1e-7,

                equal_nan=True,
            ):

                raise ValueError(
                    "Scenario baseline values mismatch"
                )

            if (
                baseline["Point_Forecast"].isna()

                & selected["Point_Forecast"].notna()

            ).any():

                raise ValueError(
                    "Scenario fabricated missing demand"
                )

        return {

            "baseline": baseline,

            "selected": selected,

            "manifest": manifest,

            "scenario_manifest":
                scenario_manifest,

            "provenance": {

                "kind":
                    source.kind,

                "baseline_run_id":
                    manifest["run_id"],

                "scenario_id":
                    source.scenario_id,

                "baseline_sha256":
                    metadata["sha256"],

                "selected_sha256":
                    selected_fingerprint["sha256"],

                "origin":
                    str(
                        baseline["Origin"].iloc[0].date()
                    ),

                "provisional":
                    provisional,
            },
        }

    def revalidate(
        self,
        source,
        context,
    ):

        current, _, metadata = (
            self.scenarios.baseline(
                source.baseline_run_id
            )
        )

        if (

            current != context["manifest"]

            or metadata["sha256"]
            != context["provenance"][
                "baseline_sha256"
            ]
        ):

            raise ProcurementUnavailable(
                "Baseline changed during planning"
            )

        if source.kind != "baseline":

            scenario = self.scenarios.get(
                source.scenario_id
            )

            expected = context[
                "scenario_manifest"
            ]

            if scenario != expected:

                raise ProcurementUnavailable(
                    "Scenario changed during planning"
                )

            artifact = scenario[
                "artifacts"
            ]["records.parquet"]

            path = safe_path(

                self.root / "scenarios",

                artifact["path"],
            )

            verify_fingerprint(

                path,

                artifact,
            )
