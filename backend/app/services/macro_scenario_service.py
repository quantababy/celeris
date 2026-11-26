
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.anomalies.contracts import (
    read_verified_artifact,
    verify_fingerprint,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.forecasting.artifacts import (
    json_safe,
)

from app.pipeline.drivers.availability import (
    MacroVintageStore,
)

from app.pipeline.simulation.macro_contracts import (
    MacroScenarioRequest,
)

from app.pipeline.simulation.macro_source import (
    MacroSourceAdapter,
)

from app.pipeline.simulation.model_registry import (
    FrozenModelRegistry,
)

from app.pipeline.simulation.feature_rebuilding import (
    FrozenMacroFeatures,
)

from app.pipeline.simulation.frozen_portfolio import (
    FrozenPortfolio,
)

from app.pipeline.simulation.artifacts import (
    ScenarioArtifactStore,
)

from app.services.analytics_service import (
    AnalyticsService,
)

from app.services.scenario_service import (
    ScenarioService,
    ScenarioUnavailable,
)


class MacroScenarioService(ScenarioService):

    def __init__(
        self,
        root=None,
        config_path=None,
        raw_dir=None,
        features_path=None,
        drivers_path=None,
    ):

        super().__init__(
            root=root,
            config_path=config_path,
        )

        self.source = MacroSourceAdapter(

            raw_dir=raw_dir,

            features_path=features_path,

            drivers_path=drivers_path,
        )

    def configuration(self):

        metadata = fingerprint_file(
            self.config_path
        )

        config = yaml.safe_load(
            self.config_path.read_text(
                encoding="utf-8"
            )
        )

        verify_fingerprint(
            self.config_path,
            metadata,
        )

        macro = config.get(
            "macro_simulation", {}
        )

        if not macro.get(
            "enabled", False
        ):

            raise ScenarioUnavailable(
                "Macroeconomic simulation disabled"
            )

        return config, metadata

    def context(self, run_id=None):

        manifest, path, metadata = self.baseline(
            run_id
        )

        stages = AnalyticsService(
            self.root
        ).manifests()

        for stage in [
            "cleaning",
            "anomalies",
            "features",
            "backtesting",
        ]:

            if stages[stage] is None:

                raise ScenarioUnavailable(
                    "Upstream stage unavailable"
                )

            if stages[stage]["run_id"] != (
                manifest["upstream_runs"][stage]
            ):

                raise ScenarioUnavailable(
                    "Upstream run changed"
                )

        source = self.source.load(

            stages["cleaning"],

            stages["features"],
        )

        inference = read_verified_artifact(

            self.root,

            manifest,

            "features/frozen_inference.parquet",
        )

        candidates = read_verified_artifact(

            self.root,

            manifest,

            "forecasts/forecast_candidates.parquet",
        )

        baseline = read_verified_artifact(

            self.root,

            manifest,

            "forecasts/forecast_p10_p50_p90.parquet",
        )

        engine, registry = (
            FrozenModelRegistry.restore(

                self.root,

                manifest,
            )
        )

        builder = FrozenMacroFeatures(
            source["driver_config"]
        )

        if inference.empty:

            raise ScenarioUnavailable(
                "Frozen inference features unavailable"
            )

        origins = pd.to_datetime(
            inference["Origin"]
        ).unique()

        if len(origins) != 1:

            raise ValueError(
                "Expected one frozen forecast origin"
            )

        origin = pd.Timestamp(
            origins[0]
        )

        if engine.training_cutoff > origin:

            raise ValueError(
                "Stored model cutoff exceeds origin"
            )

        selected = builder.selected_drivers(
            inference
        )

        if selected.empty:

            raise ScenarioUnavailable(
                "No selected economic drivers"
            )

        return {

            "manifest": manifest,

            "baseline_path": path,

            "baseline_fingerprint":
                metadata,

            "source": source,

            "inference": inference,

            "candidates": candidates,

            "baseline": baseline,

            "engine": engine,

            "registry": registry,

            "builder": builder,

            "origin": origin,

            "selected": selected,
        }

    def dimensions(self):

        self.configuration()

        context = self.context()

        source = context["source"]

        origin = context["origin"]

        vintage = MacroVintageStore(

            source["data"],

            contracts_confirmed=True,

            allow_projections=True,
        )

        snapshot = vintage.snapshot(

            origin,

            scenario="baseline",

            include_projections=True,
        )

        selected = context["selected"]

        projected = snapshot.loc[

            snapshot["Kind"].eq(
                "projection"
            )

            & snapshot["Date"].gt(origin)

            & snapshot["Indicator"].isin(
                selected["Indicator"]
            )
        ]

        indicators = []

        for indicator, group in projected.groupby(
            "Indicator"
        ):

            lead = selected.loc[
                selected["Indicator"].eq(
                    indicator
                ),

                "Lag",
            ].iloc[0]

            months = group.loc[

                group["Date"].le(
                    context["inference"][
                        "Target_Date"
                    ].max()
                ),

                "Date",
            ]

            if months.empty:
                continue

            indicators.append({

                "indicator":
                    indicator,

                "lead_months":
                    int(lead),

                "available_months": [

                    str(
                        pd.Timestamp(month).date()
                    )

                    for month in sorted(
                        months.unique()
                    )
                ],
            })

        if not indicators:

            raise ScenarioUnavailable(
                "No eligible future economic projections"
            )

        manifest = context["manifest"]

        return {

            "run_id":
                manifest["run_id"],

            "origin":
                str(origin.date()),

            "provisional":
                not manifest.get(
                    "ready_for_production",
                    False,
                ),

            "indicators":
                indicators,

            "method":
                "frozen_model_delta",

            "production_ready":
                False,
        }

    @staticmethod
    def evaluate(context, request):

        rebuilt = context["builder"].run(

            context["inference"],

            context["source"]["data"],

            request,
        )

        portfolio = FrozenPortfolio(

            context["engine"],

            mutable_features=(
                context["builder"]
                .mutable_features
            ),
        )

        output = portfolio.run(

            baseline_features=(
                rebuilt["baseline_features"]
            ),

            scenario_features=(
                rebuilt["features"]
            ),

            reference_candidates=(
                context["candidates"]
            ),

            final_forecasts=(
                context["baseline"]
            ),
        )

        return {
            **output,

            "shock_reports":
                rebuilt["shock_reports"],
        }

    def execute(self, request):

        started = datetime.now(
            timezone.utc
        )

        config, config_hash = (
            self.configuration()
        )

        macro_config = config[
            "macro_simulation"
        ]

        limits = macro_config.get(
            "limits", {}
        )

        if len(request.shocks) > limits.get(
            "maximum_assumptions", 10
        ):

            raise ValueError(
                "Too many macro assumptions"
            )

        context = self.context(
            request.baseline_run_id
        )

        manifest = context["manifest"]

        if pd.Timestamp(request.origin) != (
            context["origin"]
        ):

            raise ValueError(
                "Scenario origin mismatch"
            )

        if len(context["baseline"]) > limits.get(
            "maximum_forecast_rows",
            100000,
        ):

            raise ValueError(
                "Baseline exceeds macro row limit"
            )

        provisional = not manifest.get(
            "ready_for_production",
            False,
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
                "Explicit provisional authorization required"
            )

        output = self.evaluate(
            context,
            request,
        )

        summary = {

            **output["summary"],

            "assumption_count":
                len(request.shocks),

            "method":
                "frozen_model_delta",

            "production_ready":
                False,
        }

        sensitivity = []

        for shock in request.shocks:

            reduced = request.model_copy(
                update={
                    "shocks": tuple(

                        item

                        for item in request.shocks

                        if item.shock_id
                        != shock.shock_id
                    ),
                }
            )

            alternative = self.evaluate(
                context,
                reduced,
            )

            full = summary[
                "scenario_units"
            ]

            without = alternative[
                "summary"
            ]["scenario_units"]

            impact = (

                full - without

                if full is not None
                and without is not None

                else None
            )

            base = summary[
                "baseline_units"
            ]

            sensitivity.append({

                "shock_id":
                    shock.shock_id,

                "name":
                    shock.indicator,

                "operation":
                    shock.operation,

                "magnitude":
                    shock.magnitude,

                "marginal_impact_units":
                    impact,

                "marginal_impact_pct": (

                    impact / base * 100

                    if impact is not None
                    and base is not None
                    and base > 0

                    else None
                ),

                "absolute_impact_units": (

                    abs(impact)

                    if impact is not None

                    else None
                ),
            })

        sensitivity_frame = pd.DataFrame(

            sensitivity,

            columns=[

                "shock_id",

                "name",

                "operation",

                "magnitude",

                "marginal_impact_units",

                "marginal_impact_pct",

                "absolute_impact_units",
            ],
        )

        # Revalidate the original inputs after
        # completing all model evaluations.

        current, path, metadata = self.baseline(
            request.baseline_run_id
        )

        if (
            current != manifest

            or path != context[
                "baseline_path"
            ]

            or metadata != context[
                "baseline_fingerprint"
            ]
        ):

            raise ScenarioUnavailable(
                "Baseline changed during simulation"
            )

        verify_fingerprint(
            self.config_path,
            config_hash,
        )

        stages = AnalyticsService(
            self.root
        ).manifests()

        for stage, run_id in manifest[
            "upstream_runs"
        ].items():

            if stages[stage]["run_id"] != run_id:

                raise ScenarioUnavailable(
                    "Upstream run changed during simulation"
                )

        verified_source = self.source.load(

            stages["cleaning"],

            stages["features"],
        )

        if verified_source[
            "source_fingerprint"
        ] != context["source"][
            "source_fingerprint"
        ]:

            raise ScenarioUnavailable(
                "Macro source changed"
            )

        # Verify all registered baseline artifacts
        # again before publishing scenario results.

        for artifact_name in manifest.get(
            "artifacts", {}
        ):

            FrozenModelRegistry.verified_path(

                self.root,

                manifest,

                artifact_name,
            )

        identifier = uuid4().hex

        store = ScenarioArtifactStore(

            self.scenario_root,

            identifier,
        )

        for name in [

            "records",

            "monthly",

            "families",

            "regions",

            "series",
        ]:

            store.write_frame(

                f"{name}.parquet",

                output[name],
            )

        store.write_frame(

            "sensitivity.parquet",

            sensitivity_frame,
        )

        store.write_frame(

            "candidate_comparison.parquet",

            output["candidate_comparison"],
        )

        definition = request.model_dump(
            mode="json"
        )

        store.write_json(

            "scenario_definition.json",

            definition,
        )

        store.write_json(

            "summary.json",

            json_safe(summary),
        )

        finished = datetime.now(
            timezone.utc
        )

        return store.publish({

            "scenario_id":
                identifier,

            "name":
                request.name,

            "status":
                "completed",

            "method":
                "frozen_model_delta",

            "baseline_run_id":
                manifest["run_id"],

            "baseline_sha256":
                metadata["sha256"],

            "baseline_provisional":
                provisional,

            "model_run_id":
                context["registry"]["model_run_id"],

            "definition":
                definition,

            "summary":
                summary,

            "shock_reports":
                output["shock_reports"],

            "changed_features":
                output["changed_features"],

            "model_response_counts":
                output["model_response_counts"],

            "ml_parity":
                output["ml_parity"],

            "ensemble_parity":
                output["ensemble_parity"],

            "configuration_fingerprint":
                config_hash,

            "macro_source_fingerprint":
                context["source"][
                    "source_fingerprint"
                ],

            "production_ready":
                False,

            "started_at":
                started.isoformat(),

            "finished_at":
                finished.isoformat(),

            "duration_seconds":
                (finished - started)
                .total_seconds(),

            "warnings": [

                "Model sensitivity is not causal elasticity",

                "Scenario uncertainty is not recalibrated",

                "Model selection and weights remain frozen",

                "Not an official production forecast",
            ],
        })

    def run(self, request):

        if not isinstance(
            request,
            MacroScenarioRequest,
        ):

            request = (
                MacroScenarioRequest.model_validate(
                    request
                )
            )

        if not self.lock.acquire(
            blocking=False
        ):

            raise RuntimeError(
                "Macro simulation already running"
            )

        try:

            return self.execute(request)

        finally:

            self.lock.release()


macro_scenario_service = MacroScenarioService()
