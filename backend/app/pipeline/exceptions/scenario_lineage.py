"""Validate persisted procurement demand lineage without rescoring models."""

import json
from copy import deepcopy
from pathlib import Path, PurePosixPath
from uuid import UUID

import numpy as np
import pandas as pd
import yaml

from app.core.config import settings
from app.pipeline.anomalies.contracts import safe_path, verify_fingerprint
from app.pipeline.exceptions.identity import stable_hash
from app.pipeline.exceptions.source_registry import (
    ExceptionSourceIntegrityError,
    ExceptionSourceUnavailable,
)
from app.pipeline.forecasting.contracts import FORECAST_KEYS
from app.pipeline.procurement.forecast_adapter import ProcurementForecastAdapter
from app.pipeline.simulation.artifacts import read_scenario_manifest

BASELINE = "forecasts/forecast_p10_p50_p90.parquet"
METHODS = {
    "direct_scenario": "planner_assumption",
    "macro_scenario": "frozen_model_delta",
}
SWITCHES = {
    "baseline": "allow_baseline_forecasts",
    "direct_scenario": "allow_direct_scenarios",
    "macro_scenario": "allow_macro_scenarios",
}


class ProcurementDemandLineage:
    def __init__(self, root, lineage, verifier, allow_provisional, raw_dir=None):
        self.root = Path(root)
        self.raw_dir = Path(raw_dir or settings.RAW_DIR)
        self.lineage = lineage
        self.verifier = verifier
        self.allow_provisional = allow_provisional
        self.files = {}
        self.scenario = None
        self.identifier = None

    @staticmethod
    def require(condition, message):
        if not condition:
            raise ExceptionSourceIntegrityError(message)

    def track(self, path, metadata):
        path = Path(path).resolve()
        verify_fingerprint(path, metadata)
        previous = self.files.get(path)
        self.require(
            previous is None or previous["sha256"] == metadata["sha256"],
            "Conflicting demand dependency fingerprints",
        )
        self.files[path] = deepcopy(metadata)
        return path

    def artifact(self, root, manifest, run_id, name):
        parts = name.split("/")
        self.require(
            isinstance(run_id, str)
            and bool(run_id)
            and run_id not in {".", ".."}
            and not any(c in run_id for c in "/\\:")
            and not any(c in name for c in "\\:")
            and all(part not in {"", ".", ".."} for part in parts)
            and not PurePosixPath(name).is_absolute(),
            "Invalid demand artifact identifier",
        )
        metadata = manifest["artifacts"][name]
        relative = f"runs/{run_id}/{name}"
        self.require(
            metadata["path"].replace("\\", "/") == relative,
            "Demand dependency artifact ownership mismatch",
        )
        expected = Path(root).resolve() / relative
        path = safe_path(Path(root), metadata["path"])
        self.require(
            path == expected,
            "Demand dependency artifact ownership mismatch",
        )
        return self.track(path, metadata)

    def read_json(self, root, manifest, run_id, name):
        path = self.artifact(root, manifest, run_id, name)
        value = json.loads(path.read_text(encoding="utf-8"))
        verify_fingerprint(path, self.files[path])
        self.require(isinstance(value, dict), "Invalid demand dependency JSON")
        return value

    def read_scenario(self):
        root = self.root / "scenarios"
        path = root.resolve() / "runs" / self.identifier / "scenario_manifest.json"
        self.require(path.resolve() == path, "Scenario manifest ownership mismatch")
        return read_scenario_manifest(root, self.identifier)

    def verify_macro(self, scenario, forecast, origin):
        run_id = forecast["run_id"]
        registry = self.read_json(self.root, forecast, run_id, "models/registry.json")
        model_id = registry["model_run_id"]
        self.require(
            UUID(model_id).hex == model_id
            and registry["format_version"] == 1
            and registry["forecast_run_id"] == run_id
            and scenario.get("model_run_id") == model_id,
            "Frozen model lineage mismatch",
        )
        package_name = f"models/{model_id}/manifest.json"
        package = self.read_json(self.root, forecast, run_id, package_name)
        self.require(
            package["run_id"] == model_id
            and package["training_cutoff"] == registry["training_cutoff"]
            and pd.Timestamp(registry["training_cutoff"]) <= pd.Timestamp(origin),
            "Frozen model package identity or training cutoff mismatch",
        )
        artifacts = package["artifacts"]
        self.require(isinstance(artifacts, dict) and bool(artifacts),
                     "Invalid frozen model package inventory")
        expected = {package_name, *(f"models/{model_id}/{name}" for name in artifacts)}
        self.require(
            expected == set(registry["model_artifacts"])
            and len(expected) == len(registry["model_artifacts"]),
            "Frozen model inventory mismatch",
        )
        for name in artifacts:
            self.require(
                Path(name).name == name and "/" not in name and "\\" not in name,
                "Invalid frozen model artifact name",
            )
            self.artifact(self.root, forecast, run_id, f"models/{model_id}/{name}")
        for name in ("features/frozen_inference.parquet", "forecasts/forecast_candidates.parquet"):
            self.artifact(self.root, forecast, run_id, name)
        # These are historical execution results, not a fresh model parity test.
        for name in ("ml_parity", "ensemble_parity"):
            self.require(scenario[name].get("passed") is True,
                         "Saved macro parity did not pass")
        features = self.lineage.features()
        self.verifier.verify_manifest("features", features)
        feature_config = yaml.safe_load(self.verifier.path("features").read_text(encoding="utf-8"))
        drivers = yaml.safe_load(self.verifier.path("drivers").read_text(encoding="utf-8"))
        availability = drivers.get("availability", {})
        if not (availability.get("contracts_confirmed") and availability.get("allow_projections")):
            raise ExceptionSourceUnavailable("Macro source contracts or projections disabled")
        source_name = feature_config.get("sources", {}).get("macro_source", "macro")
        metadata = self.lineage.cleaning()["source_fingerprints"][source_name]
        self.require(scenario["macro_source_fingerprint"] == metadata,
                     "Macro source provenance mismatch")
        filename = metadata["filename"]
        self.require(
            Path(filename).name == filename and filename not in {"", ".", ".."}
            and not any(c in filename for c in "/\\:"),
            "Invalid macro source filename",
        )
        self.track(safe_path(self.raw_dir, filename), metadata)

    def verify(self, plan):
        try:
            return self._verify(plan)
        except (ExceptionSourceUnavailable, ExceptionSourceIntegrityError):
            raise
        except (ValueError, TypeError, KeyError, AttributeError, RuntimeError, OSError, AssertionError) as error:
            raise ExceptionSourceIntegrityError("Procurement demand dependency validation failed") from error

    def _verify(self, plan):
        source = plan["source"]
        kind = source["kind"]
        self.require(kind in SWITCHES, "Unknown procurement demand source")
        forecast = self.lineage.forecasting()
        if source.get("baseline_run_id") != forecast["run_id"]:
            raise ExceptionSourceUnavailable("Procurement baseline lineage mismatch")
        baseline_meta = forecast["artifacts"][BASELINE]
        self.require(source["baseline_sha256"] == baseline_meta["sha256"],
                     "Procurement baseline fingerprint mismatch")
        provisional = not forecast.get("ready_for_production", False)
        self.require(source["provisional"] is provisional, "Procurement provisional provenance mismatch")
        # Inventory remains planner-supplied even when the forecast is not provisional.
        if not self.allow_provisional:
            raise ExceptionSourceUnavailable("Provisional procurement source not authorized")
        self.verifier.verify_manifest("procurement", plan)
        plan_id = UUID(plan["plan_id"]).hex
        self.require(plan["plan_id"] == plan_id, "Invalid persisted procurement identity")
        plan_root = self.root / "procurement"
        for name in plan["artifacts"]:
            self.artifact(plan_root, plan, plan_id, name)
        plan_definition = self.read_json(plan_root, plan, plan_id, "plan_definition.json")
        self.require(
            plan_definition.get("source") == {
                "kind": kind,
                "baseline_run_id": source["baseline_run_id"],
                "scenario_id": source.get("scenario_id"),
            }
            and plan_definition.get("planning_date") == plan.get("planning_date"),
            "Procurement plan definition mismatch",
        )
        if provisional:
            self.require(plan_definition.get("allow_provisional") is True,
                         "Procurement plan lacked provisional authorization")
        config = yaml.safe_load(self.verifier.path("procurement").read_text(encoding="utf-8"))
        if not config.get("planning", {}).get(SWITCHES[kind], True):
            raise ExceptionSourceUnavailable("Selected procurement demand source disabled")
        if provisional and not config.get("release", {}).get("allow_provisional_forecasts", False):
            raise ExceptionSourceUnavailable("Provisional procurement forecast disabled")
        self.artifact(self.root, forecast, forecast["run_id"], BASELINE)
        adapter = ProcurementForecastAdapter(self.root, config)
        baseline_raw, _ = adapter.read_frame(self.root, forecast, BASELINE)
        baseline = adapter.prepare(baseline_raw, "Point_Forecast")
        origin = str(baseline["Origin"].iloc[0].date())
        self.require(source["origin"] == origin, "Procurement forecast origin mismatch")

        provenance = {
            "kind": kind,
            "plan_id": plan_id,
            "plan_manifest_sha256": stable_hash(plan),
            "baseline_run_id": forecast["run_id"],
            "baseline_sha256": baseline_meta["sha256"],
            "selected_sha256": source["selected_sha256"],
            "origin": origin,
            "stored_dependency_integrity_verified": True,
            "model_parity_recomputed": False,
            "production_ready": False,
        }
        if kind == "baseline":
            self.require(source.get("scenario_id") is None, "Baseline cannot reference a scenario")
            self.require(source["selected_sha256"] == baseline_meta["sha256"],
                         "Baseline selected demand fingerprint mismatch")
            self.revalidate()
            return provenance

        self.identifier = UUID(source["scenario_id"]).hex
        scenario_root = self.root / "scenarios"
        scenario = self.read_scenario()
        if scenario is None or scenario.get("status") != "completed":
            raise ExceptionSourceUnavailable("Completed selected scenario unavailable")
        self.require(scenario.get("scenario_id") == self.identifier, "Scenario identity mismatch")
        self.require(scenario.get("method") == METHODS[kind], "Scenario method mismatch")
        if scenario.get("baseline_run_id") != forecast["run_id"]:
            raise ExceptionSourceUnavailable("Scenario baseline lineage mismatch")
        selected_meta = scenario["artifacts"]["records.parquet"]
        self.require(scenario["baseline_sha256"] == baseline_meta["sha256"],
                     "Scenario baseline fingerprint mismatch")
        self.require(source["selected_sha256"] == selected_meta["sha256"],
                     "Scenario selected fingerprint mismatch")
        self.require(scenario["baseline_provisional"] is provisional,
                     "Scenario provisional provenance mismatch")
        self.require(scenario.get("production_ready") is False, "Unsupported scenario release state")
        self.verifier.verify("simulation", scenario["configuration_fingerprint"])
        simulation_config = yaml.safe_load(self.verifier.path("simulation").read_text(encoding="utf-8"))
        if provisional and not simulation_config.get("execution", {}).get("allow_provisional_baseline", False):
            raise ExceptionSourceUnavailable("Provisional scenario baseline disabled")
        if kind == "macro_scenario" and not simulation_config.get("macro_simulation", {}).get("enabled", False):
            raise ExceptionSourceUnavailable("Macro scenario simulation disabled")
        # Verify every artifact listed in the saved scenario inventory.
        for name in scenario["artifacts"]:
            self.artifact(scenario_root, scenario, self.identifier, name)
        definition = self.read_json(scenario_root, scenario, self.identifier, "scenario_definition.json")
        self.require(definition == scenario["definition"] and definition.get("baseline_run_id") == forecast["run_id"],
                     "Scenario definition mismatch")
        if provisional:
            self.require(definition.get("allow_provisional") is True, "Scenario lacked provisional authorization")
        records, _ = adapter.read_frame(scenario_root, scenario, "records.parquet")
        selected = adapter.prepare(records, "Scenario_Units")
        recorded = adapter.prepare(records, "Baseline_Units")
        pd.testing.assert_frame_equal(baseline[FORECAST_KEYS], selected[FORECAST_KEYS], check_dtype=False)
        pd.testing.assert_frame_equal(baseline[FORECAST_KEYS], recorded[FORECAST_KEYS], check_dtype=False)
        expected = baseline["Point_Forecast"].to_numpy(dtype=float, na_value=np.nan)
        actual = recorded["Point_Forecast"].to_numpy(dtype=float, na_value=np.nan)
        self.require(np.allclose(expected, actual, atol=1e-6, rtol=1e-7, equal_nan=True),
                     "Scenario baseline values mismatch")
        self.require(np.array_equal(np.isnan(expected), selected["Point_Forecast"].isna().to_numpy()),
                     "Scenario demand availability mismatch")
        if kind == "macro_scenario":
            self.require(str(pd.Timestamp(definition["origin"]).date()) == origin, "Macro scenario origin mismatch")
            self.verify_macro(scenario, forecast, origin)
        self.scenario = deepcopy(scenario)
        self.revalidate()
        return {
            **provenance,
            "scenario_id": self.identifier,
            "scenario_manifest_sha256": stable_hash(scenario),
            "scenario_configuration_sha256": scenario["configuration_fingerprint"]["sha256"],
            "model_run_id": scenario.get("model_run_id"),
            "macro_source_sha256": (scenario["macro_source_fingerprint"]["sha256"]
                                    if kind == "macro_scenario" else None),
        }

    def revalidate(self):
        try:
            if self.identifier is not None:
                self.require(self.read_scenario() == self.scenario,
                             "Scenario manifest changed during collection")
            for path, metadata in self.files.items():
                verify_fingerprint(path, metadata)
        except (ValueError, TypeError, KeyError, OSError, RuntimeError) as error:
            if isinstance(error, ExceptionSourceIntegrityError):
                raise
            raise ExceptionSourceIntegrityError("Demand dependency changed during collection") from error
