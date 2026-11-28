
import json

import numpy as np
import pandas as pd
import pytest
import yaml

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.anomalies.artifacts import (
    AnomalyArtifactStore,
)

from app.pipeline.features.artifacts import (
    FeatureArtifactStore,
)

from app.pipeline.forecasting.reports import (
    BacktestArtifactStore,
)

from app.pipeline.forecasting.artifacts import (
    ForecastArtifactStore,
    read_forecast_manifest,
)

from app.pipeline.forecasting.training import (
    MLForecastEngine,
)

from app.pipeline.forecasting.ensemble import (
    ForecastEnsemble,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.simulation.model_registry import (
    FrozenModelRegistry,
)

from app.services.macro_scenario_service import (
    MacroScenarioService,
)

from app.services.scenario_service import (
    ScenarioUnavailable,
)

from app.api.v1.routes import (
    macro_scenarios,
)


ORIGIN = pd.Timestamp("2026-10-01")

BASELINE_ARTIFACT = (
    "forecasts/forecast_p10_p50_p90.parquet"
)


def write_yaml(path, content):

    path.write_text(
        yaml.safe_dump(content),
        encoding="utf-8",
    )

    return fingerprint_file(path)


def macro_features(frame, values):

    result = frame.copy()

    result["macro_ipi_target_selected"] = 1

    result["macro_ipi_target_lead"] = 0

    result["macro_ipi_target_available"] = 1

    result["macro_ipi_target_uses_projection"] = 1

    result["macro_ipi_target_value"] = values

    return result


@pytest.fixture
def workspace(tmp_path):

    root = tmp_path / "outputs"

    raw = tmp_path / "raw"

    raw.mkdir()

    root.mkdir()

    features_path = tmp_path / "features.yaml"

    drivers_path = tmp_path / "drivers.yaml"

    simulation_path = tmp_path / "simulation.yaml"

    macro_path = raw / "macro.csv"

    # October actual: 100
    # November projection: 200
    # December projection: 310
    #
    # Monthly differences:
    # November = 100
    # December = 110

    macro = pd.DataFrame({

        "Date": [
            "2026-10-01",
            "2026-11-01",
            "2026-12-01",
        ],

        "Indicator": "IPI",

        "Value": [
            100.0,
            200.0,
            310.0,
        ],

        "Available_Date": [
            "2026-10-01",
            "2026-10-31",
            "2026-10-31",
        ],

        "Kind": [
            "actual",
            "projection",
            "projection",
        ],

        "Scenario": "baseline",
    })

    macro.to_csv(
        macro_path,
        index=False,
    )

    macro_hash = fingerprint_file(
        macro_path
    )

    features_hash = write_yaml(

        features_path,

        {
            "sources": {
                "macro_source": "macro",

                "macro_columns": {
                    column: column

                    for column in macro.columns
                },
            },
        },
    )

    drivers_hash = write_yaml(

        drivers_path,

        {
            "indicators": ["ipi"],

            "availability": {
                "contracts_confirmed": True,
                "allow_projections": True,
            },

            "transformations": {
                "methods": [
                    "level",
                    "diff_1",
                ],
            },

            "leadlag": {
                "maximum_lag": 12,
                "indicator_transform": "diff_1",
            },

            "features": {
                "include_target_aligned": True,
            },
        },
    )

    write_yaml(

        simulation_path,

        {
            "execution": {
                "allow_provisional_baseline": True,
            },

            "macro_simulation": {
                "enabled": True,

                "limits": {
                    "maximum_assumptions": 10,
                    "maximum_forecast_rows": 100000,
                },
            },
        },
    )

    # Construct complete upstream lineage.

    ArtifactStore(
        root,
        "ws1",
    ).publish({

        "run_id": "ws1",

        "status": "completed_provisional",

        "source_fingerprints": {
            "macro": macro_hash,
        },
    })

    AnomalyArtifactStore(
        root,
        "ws2",
    ).publish({

        "run_id": "ws2",

        "status": "completed_provisional",

        "upstream_run_id": "ws1",
    })

    FeatureArtifactStore(
        root,
        "ws3",
    ).publish({

        "run_id": "ws3",

        "status": "completed_provisional",

        "upstream_run_id": "ws2",

        "cleaning_run_id": "ws1",

        "configuration_fingerprints": {

            "features": features_hash,

            "drivers": drivers_hash,
        },
    })

    BacktestArtifactStore(
        root,
        "ws4",
    ).publish({

        "run_id": "ws4",

        "status": "completed_provisional",

        "upstream_run_id": "ws3",
    })

    # Build synthetic model-training features.

    dates = pd.date_range(

        "2019-01-01",

        periods=80,

        freq="MS",
    )

    values = np.linspace(
        30,
        180,
        len(dates),
    )

    training = pd.DataFrame({

        "Origin": dates,

        "Target_Date":
            dates + pd.DateOffset(months=1),

        "Horizon": 1,

        "SKU_ID": "A",

        "Region": "India",

        "Product_Family": "Brakes",

        "history_cutoff": dates,

        "Target_Available_Date":
            dates + pd.DateOffset(months=1),

        "dataset_role": "training",

        "lag_1": 100.0,

        "rolling_12_count": 12,

        "Target": values * 3,
    })

    training = macro_features(
        training,
        values,
    )

    model_config = {

        "forecast": {
            "horizon": 19,
        },

        "machine_learning": {

            "minimum_training_rows": 20,

            "num_threads": 2,

            "tweedie": {

                "n_estimators": 60,

                "min_child_samples": 5,
            },

            "hurdle": {

                "n_estimators": 60,

                "min_child_samples": 5,

                "minimum_positive_rows": 20,
            },

            "ensemble": {

                "weights": {

                    "seasonal_naive": 1,

                    "lightgbm_tweedie": 2,

                    "lightgbm_hurdle": 1,
                },

                "minimum_available_models": 2,
            },
        },
    }

    engine = MLForecastEngine(
        config=model_config
    ).fit(

        training,

        as_of=ORIGIN,
    )

    inference = pd.DataFrame({

        "Origin": ORIGIN,

        "Target_Date": pd.to_datetime([
            "2026-11-01",
            "2026-12-01",
        ]),

        "Horizon": [1, 2],

        "SKU_ID": "A",

        "Region": "India",

        "Product_Family": "Brakes",

        "history_cutoff": ORIGIN,

        "dataset_role": "inference",

        "lag_1": 100.0,

        "rolling_12_count": 12,
    })

    inference = macro_features(

        inference,

        [100.0, 110.0],
    )

    ml = engine.predict(
        inference
    )

    statistical = inference[
        FORECAST_KEYS
    ].copy()

    statistical["Model"] = (
        "seasonal_naive"
    )

    statistical["Prediction"] = 100.0

    statistical["Method"] = (
        "seasonal_naive"
    )

    candidates = pd.concat(

        [ml, statistical],

        ignore_index=True,
    )

    ensemble = ForecastEnsemble(

        **model_config[
            "machine_learning"
        ]["ensemble"]

    ).predict(candidates)

    candidates = pd.concat(

        [candidates, ensemble],

        ignore_index=True,
    )

    baseline = inference[
        FORECAST_KEYS
    ].copy()

    baseline["Product_Family"] = "Brakes"

    baseline["Selected_Model"] = "ensemble"

    baseline = baseline.merge(

        ensemble[
            FORECAST_KEYS + ["Prediction"]
        ].rename(

            columns={
                "Prediction": "Point_Forecast",
            },
        ),

        on=FORECAST_KEYS,

        validate="one_to_one",
    )

    baseline["Lifecycle_Fixed_Zero"] = False

    baseline["Event_Multiplier"] = 1.0

    baseline["P10"] = (
        baseline["Point_Forecast"] * 0.8
    )

    baseline["P50"] = (
        baseline["Point_Forecast"]
    )

    baseline["P90"] = (
        baseline["Point_Forecast"] * 1.2
    )

    baseline["Quantile_Method"] = (
        "synthetic_fixture"
    )

    store = ForecastArtifactStore(

        root,

        "baseline",
    )

    registry = FrozenModelRegistry.persist(

        store,

        engine,

        forecast_run_id="baseline",
    )

    store.write_frame(

        "features/frozen_inference.parquet",

        inference,
    )

    store.write_frame(

        "forecasts/forecast_candidates.parquet",

        candidates,
    )

    store.write_frame(

        BASELINE_ARTIFACT,

        baseline,
    )

    manifest = store.publish({

        "run_id": "baseline",

        "status": "completed_provisional",

        "ready_for_production": False,

        "upstream_runs": {

            "cleaning": "ws1",

            "anomalies": "ws2",

            "features": "ws3",

            "backtesting": "ws4",
        },
    })

    service = MacroScenarioService(

        root=root,

        raw_dir=raw,

        config_path=simulation_path,

        features_path=features_path,

        drivers_path=drivers_path,
    )

    return {

        "root": root,

        "service": service,

        "macro_path": macro_path,

        "drivers_path": drivers_path,

        "simulation_path": simulation_path,

        "baseline": baseline,

        "manifest": manifest,

        "registry": registry,
    }


def payload(
    magnitude=10,
    shocks=True,
    allow_provisional=True,
):

    return {

        "name": "Industrial production scenario",

        "baseline_run_id": "baseline",

        "origin": "2026-10-01",

        "allow_provisional": allow_provisional,

        "shocks": [

            {
                "shock_id": "ipi_growth",

                "indicator": "ipi",

                "operation": "percentage",

                "magnitude": magnitude,

                "start": "2026-11-01",

                "end": "2026-12-01",

                "rationale":
                    "Synthetic projection stress test",
            }

        ] if shocks else [],
    }


@pytest.fixture
def client(workspace, monkeypatch):

    monkeypatch.setattr(

        macro_scenarios,

        "macro_scenario_service",

        workspace["service"],
    )

    app = FastAPI()

    app.include_router(

        macro_scenarios.router,

        prefix="/api/v1",
    )

    return TestClient(app)


def test_verified_baseline_dimensions(
    workspace,
):

    result = workspace[
        "service"
    ].dimensions()

    assert result["run_id"] == "baseline"

    assert result["origin"] == (
        "2026-10-01"
    )

    assert result["provisional"]

    assert len(result["indicators"]) == 1

    indicator = result["indicators"][0]

    assert indicator["indicator"] == "ipi"

    assert indicator["lead_months"] == 0

    assert indicator["available_months"] == [

        "2026-11-01",

        "2026-12-01",
    ]


def test_zero_shock_final_identity(
    workspace,
):

    result = workspace["service"].run(

        payload(shocks=False)
    )

    assert result["ml_parity"]["passed"]

    assert result["ensemble_parity"]["passed"]

    assert result["changed_features"] == []

    assert result["summary"][
        "delta_units"
    ] == pytest.approx(0)

    assert result["summary"][
        "scenario_units"
    ] == pytest.approx(

        result["summary"][
            "baseline_units"
        ]
    )


def test_economic_projection_response(
    workspace,
):

    service = workspace["service"]

    result = service.run(
        payload(10)
    )

    assert result["status"] == "completed"

    assert result["method"] == (
        "frozen_model_delta"
    )

    assert result["summary"][
        "delta_units"
    ] > 0

    assert (
        "macro_ipi_target_value"
        in result["changed_features"]
    )

    assert result["ml_parity"]["passed"]

    assert result["ensemble_parity"]["passed"]

    assert not result["production_ready"]

    assert result["shock_reports"][0][
        "affected_projections"
    ] == 2


def test_negative_economic_response(
    workspace,
):

    result = workspace["service"].run(

        payload(-10)
    )

    assert result["summary"][
        "delta_units"
    ] < 0


def test_provisional_requires_permission(
    workspace,
):

    with pytest.raises(
        ScenarioUnavailable,
        match="authorization",
    ):

        workspace["service"].run(

            payload(
                allow_provisional=False
            )
        )


def test_scenario_artifacts_persisted(
    workspace,
):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    identifier = result[
        "scenario_id"
    ]

    restored = service.get(
        identifier
    )

    assert restored["summary"] == (
        result["summary"]
    )

    assert restored["baseline_is_latest"]

    expected = {

        "records.parquet",

        "monthly.parquet",

        "families.parquet",

        "regions.parquet",

        "series.parquet",

        "sensitivity.parquet",

        "candidate_comparison.parquet",

        "scenario_definition.json",

        "summary.json",
    }

    assert expected.issubset(
        restored["artifacts"]
    )


def test_monthly_report_coherence(
    workspace,
):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    monthly = service.results(

        result["scenario_id"],

        report="monthly",
    )

    assert monthly["total"] == 2

    total = sum(

        row["scenario_units"]

        for row in monthly["items"]
    )

    assert total == pytest.approx(

        result["summary"][
            "scenario_units"
        ]
    )


def test_single_shock_sensitivity(
    workspace,
):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    report = service.results(

        result["scenario_id"],

        report="sensitivity",
    )

    assert report["total"] == 1

    assert report["items"][0][
        "marginal_impact_units"
    ] == pytest.approx(

        result["summary"][
            "delta_units"
        ]
    )


def test_baseline_and_models_immutable(
    workspace,
):

    root = workspace["root"]

    manifest = workspace["manifest"]

    fingerprints = {

        name: fingerprint_file(
            root / metadata["path"]
        )["sha256"]

        for name, metadata in manifest[
            "artifacts"
        ].items()
    }

    macro_hash = fingerprint_file(

        workspace["macro_path"]

    )["sha256"]

    workspace["service"].run(
        payload()
    )

    for name, metadata in manifest[
        "artifacts"
    ].items():

        assert fingerprint_file(

            root / metadata["path"]

        )["sha256"] == fingerprints[name]

    assert fingerprint_file(

        workspace["macro_path"]

    )["sha256"] == macro_hash

    assert read_forecast_manifest(
        root
    ) == manifest


def test_tampered_macro_source_rejected(
    workspace,
):

    with workspace["macro_path"].open(

        "a",

        encoding="utf-8",

    ) as file:

        file.write("\n")

    with pytest.raises(ValueError):

        workspace["service"].run(
            payload()
        )


def test_no_fabricated_scenario_intervals(
    workspace,
):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    report = service.results(

        result["scenario_id"],

        report="records",
    )

    assert report["total"] == 2

    for row in report["items"]:

        assert row["Scenario_P10"] is None

        assert row["Scenario_P50"] is None

        assert row["Scenario_P90"] is None

        assert row[
            "Scenario_Interval_Status"
        ] == "not_recalibrated"


def test_complete_macro_api_execution(
    client,
):

    baseline = client.get(

        "/api/v1/macro-scenarios/baseline"
    )

    assert baseline.status_code == 200

    response = client.post(

        "/api/v1/macro-scenarios/run",

        json=payload(10),
    )

    assert response.status_code == 200, (
        response.text
    )

    result = response.json()

    identifier = result["scenario_id"]

    restored = client.get(

        f"/api/v1/macro-scenarios/{identifier}"
    )

    assert restored.status_code == 200

    monthly = client.get(

        f"/api/v1/macro-scenarios/{identifier}/results",

        params={
            "report": "monthly",
        },
    )

    assert monthly.status_code == 200

    assert monthly.json()["total"] == 2

    print(
        "\nMACRO SCENARIO SUMMARY"
    )

    print(
        json.dumps(
            result["summary"],
            indent=2,
        )
    )

    print(
        "\nML MODEL PARITY"
    )

    print(result["ml_parity"])

    print(
        "\nENSEMBLE PARITY"
    )

    print(result["ensemble_parity"])

    print(
        "\nMODIFIED FEATURES"
    )

    print(result["changed_features"])

    print(
        "\nMONTHLY RESULTS"
    )

    print(

        pd.DataFrame(
            monthly.json()["items"]
        ).to_string(index=False)
    )

    print(
        "\nCOMPLETE MACRO API SMOKE TEST PASSED"
    )
def test_candidate_comparison_report(
    workspace,
):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    report = service.results(

        result["scenario_id"],

        report="candidate_comparison",
    )

    assert report["total"] > 0

    rows = pd.DataFrame(
        report["items"]
    )

    statistical = rows.loc[

        rows["Model"].eq(
            "seasonal_naive"
        )
    ]

    assert not statistical.empty

    assert statistical[
        "Delta_Units"
    ].eq(0).all()


def test_tampered_model_rejected(
    workspace,
):

    manifest = workspace["manifest"]

    registry = workspace["registry"]

    model_id = registry["model_run_id"]

    name = (
        f"models/{model_id}/manifest.json"
    )

    path = workspace["root"] / manifest[
        "artifacts"
    ][name]["path"]

    with path.open(

        "a",

        encoding="utf-8",

    ) as file:

        file.write("\n ")

    with pytest.raises(ValueError):

        workspace["service"].run(
            payload()
        )


from app.services.procurement_service import (
    ProcurementService,
)

from app.pipeline.procurement.forecast_adapter import (
    ProcurementUnavailable,
)


def procurement_payload(
    scenario_id=None,
    source_kind="baseline",
):

    source = {
        "kind": source_kind,
        "baseline_run_id": "baseline",
    }

    if scenario_id is not None:
        source["scenario_id"] = scenario_id

    return {
        "name": "Economic procurement experiment",

        "planning_date": "2026-11-01",

        "source": source,

        "records": [{
            "inventory": {
                "sku": "A",
                "region": "India",
                "as_of": "2026-11-01",
                "on_hand": 20,
                "on_order": 0,
                "backorders": 0,
            },

            "supplier": {
                "lead_time_days": 30,
                "review_days": 31,
                "minimum_order_quantity": 0,
                "pack_size": 1,
                "unit_cost": 50,
                "currency": "INR",
            },

            "safety_stock": {
                "method": "manual",
                "manual_units": 25,
                "evidence_reference":
                    "Synthetic planning buffer",
            },
        }],

        "input_reference":
            "Synthetic inventory snapshot",

        "allow_provisional": True,

        "compare_with_baseline": True,
    }


def test_macro_to_procurement(workspace):

    macro = workspace["service"].run(
        payload(10)
    )

    service = ProcurementService(
        workspace["root"]
    )

    baseline = service.run(
        procurement_payload()
    )

    scenario = service.run(
        procurement_payload(
            scenario_id=macro["scenario_id"],
            source_kind="macro_scenario",
        )
    )

    old = baseline["summary"][
        "complete_recommended_units"
    ]

    new = scenario["summary"][
        "complete_recommended_units"
    ]

    assert old is not None
    assert new is not None

    assert new > old

    comparison = scenario[
        "comparison_summary"
    ]

    assert comparison[
        "complete_delta_order_units"
    ] == new - old

    assert comparison[
        "known_delta_cost_by_currency"
    ]["INR"] == pytest.approx(
        (new - old) * 50
    )

    assert not scenario["production_ready"]

    assert not scenario[
        "automatic_purchase_order"
    ]


def test_macro_zero_shock_procurement(workspace):

    macro = workspace["service"].run(
        payload(shocks=False)
    )

    service = ProcurementService(
        workspace["root"]
    )

    result = service.run(
        procurement_payload(
            scenario_id=macro["scenario_id"],
            source_kind="macro_scenario",
        )
    )

    assert result["comparison_summary"][
        "complete_delta_order_units"
    ] == 0


def test_macro_negative_procurement(workspace):

    macro = workspace["service"].run(
        payload(-10)
    )

    service = ProcurementService(
        workspace["root"]
    )

    result = service.run(
        procurement_payload(
            scenario_id=macro["scenario_id"],
            source_kind="macro_scenario",
        )
    )

    assert result["comparison_summary"][
        "complete_delta_order_units"
    ] < 0


def test_macro_procurement_wrong_method(workspace):

    macro = workspace["service"].run(
        payload(10)
    )

    service = ProcurementService(
        workspace["root"]
    )

    with pytest.raises(
        ValueError,
        match="method",
    ):
        service.run(
            procurement_payload(
                scenario_id=macro["scenario_id"],
                source_kind="direct_scenario",
            )
        )


def test_macro_procurement_immutable(workspace):

    macro = workspace["service"].run(
        payload(10)
    )

    root = workspace["root"]

    artifacts = macro["artifacts"]

    before = {
        name: fingerprint_file(
            root / "scenarios" / meta["path"]
        )["sha256"]

        for name, meta in artifacts.items()
    }

    service = ProcurementService(root)

    service.run(
        procurement_payload(
            scenario_id=macro["scenario_id"],
            source_kind="macro_scenario",
        )
    )

    after = {
        name: fingerprint_file(
            root / "scenarios" / meta["path"]
        )["sha256"]

        for name, meta in artifacts.items()
    }

    assert before == after

    assert read_forecast_manifest(
        root
    ) == workspace["manifest"]


def test_macro_procurement_smoke(workspace):

    service = ProcurementService(
        workspace["root"]
    )

    results = []

    for magnitude in [-10, 0, 10]:

        macro = workspace["service"].run(
            payload(magnitude)
        )

        plan = service.run(
            procurement_payload(
                scenario_id=macro["scenario_id"],
                source_kind="macro_scenario",
            )
        )

        summary = plan["summary"]

        comparison = plan[
            "comparison_summary"
        ]

        results.append({
            "IPI_Shock_Pct": magnitude,

            "Demand_Impact_Pct":
                macro["summary"]["delta_pct"],

            "Recommended_Units":
                summary["complete_recommended_units"],

            "Additional_Units":
                comparison["complete_delta_order_units"],

            "Estimated_Cost_INR":
                summary[
                    "known_estimated_cost_by_currency"
                ]["INR"],

            "Additional_Cost_INR":
                comparison[
                    "known_delta_cost_by_currency"
                ]["INR"],

            "ML_Parity":
                macro["ml_parity"]["passed"],

            "Ensemble_Parity":
                macro["ensemble_parity"]["passed"],
        })

    report = pd.DataFrame(results)

    assert report.loc[
        report["IPI_Shock_Pct"].eq(0),
        "Additional_Units",
    ].iloc[0] == 0

    assert report.loc[
        report["IPI_Shock_Pct"].eq(10),
        "Additional_Units",
    ].iloc[0] > 0

    assert report.loc[
        report["IPI_Shock_Pct"].eq(-10),
        "Additional_Units",
    ].iloc[0] < 0

    print("\nECONOMIC PROCUREMENT SENSITIVITY")

    print(
        report.round(4).to_string(index=False)
    )

    print(
        "\nMACRO TO PROCUREMENT SMOKE TEST PASSED"
    )


def test_exception_demand_lineage_real_macro(workspace):
    from copy import deepcopy
    from app.core.config import settings
    from app.services.analytics_service import AnalyticsService
    from app.pipeline.exceptions.source_lineage import (
        ExceptionLineageValidator, ExceptionConfigurationVerifier,
    )
    from app.pipeline.exceptions.scenario_lineage import ProcurementDemandLineage
    from app.pipeline.exceptions.source_registry import ExceptionSourceIntegrityError
    from app.pipeline.ingestion.runner import atomic_write_json

    macro = workspace["service"].run(payload(10))
    root = workspace["root"]
    plan = ProcurementService(root).run(procurement_payload(
        scenario_id=macro["scenario_id"], source_kind="macro_scenario"))
    def guard():
        return ProcurementDemandLineage(
            root, ExceptionLineageValidator(AnalyticsService(root).manifests()),
            ExceptionConfigurationVerifier(settings.BASE_DIR / "config", overrides={
                "simulation": workspace["simulation_path"],
                "features": workspace["service"].source.features_path,
                "drivers": workspace["drivers_path"],
            }), True, raw_dir=workspace["macro_path"].parent,
        )
    checked = guard()
    result = checked.verify(plan)
    assert result["model_run_id"] == workspace["registry"]["model_run_id"]
    assert result["stored_dependency_integrity_verified"] is True
    assert result["model_parity_recomputed"] is False
    checked.revalidate()
    path = root / "scenarios" / "runs" / macro["scenario_id"] / "scenario_manifest.json"
    for field, value in (("model_run_id", "0" * 32), ("ml_parity", {"passed": False}),
                         ("macro_source_fingerprint", {"sha256": "0" * 64})):
        changed = deepcopy(macro)
        changed[field] = value
        atomic_write_json(path, changed)
        with pytest.raises(ExceptionSourceIntegrityError):
            guard().verify(plan)
        atomic_write_json(path, macro)
    name = next(name for name in workspace["registry"]["model_artifacts"]
                if not name.endswith("manifest.json"))
    model_path = root / workspace["manifest"]["artifacts"][name]["path"]
    with model_path.open("ab") as file:
        file.write(b"corrupt frozen model")
    with pytest.raises(ExceptionSourceIntegrityError):
        checked.revalidate()
    with pytest.raises(ExceptionSourceIntegrityError):
        guard().verify(plan)
