
import pandas as pd
import pytest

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

from app.services.scenario_service import (
    ScenarioService,
)

from app.services.procurement_service import (
    ProcurementService,
)

from app.pipeline.procurement.forecast_adapter import (
    ProcurementUnavailable,
)

from app.api.v1.routes import (
    procurement,
)


BASELINE_ARTIFACT = (
    "forecasts/forecast_p10_p50_p90.parquet"
)


@pytest.fixture
def workspace(tmp_path):

    ArtifactStore(
        tmp_path,
        "ws1",
    ).publish({

        "run_id": "ws1",

        "status":
            "completed_provisional",
    })

    AnomalyArtifactStore(
        tmp_path,
        "ws2",
    ).publish({

        "run_id": "ws2",

        "status":
            "completed_provisional",

        "upstream_run_id":
            "ws1",
    })

    FeatureArtifactStore(
        tmp_path,
        "ws3",
    ).publish({

        "run_id": "ws3",

        "status":
            "completed_provisional",

        "upstream_run_id":
            "ws2",

        "cleaning_run_id":
            "ws1",
    })

    BacktestArtifactStore(
        tmp_path,
        "ws4",
    ).publish({

        "run_id": "ws4",

        "status":
            "completed_provisional",

        "upstream_run_id":
            "ws3",
    })

    dates = pd.date_range(

        "2026-11-01",

        periods=3,

        freq="MS",
    )

    frame = pd.DataFrame({

        "Origin":
            pd.Timestamp("2026-10-01"),

        "Target_Date":
            dates,

        "Horizon":
            [1, 2, 3],

        "SKU_ID":
            "A",

        "Region":
            "India",

        "Product_Family":
            "Brakes",

        "Point_Forecast":
            [3000.0, 6200.0, 3100.0],

        "Quantile_Method":
            "synthetic",

        "Lifecycle_Fixed_Zero":
            False,
    })

    frame["P10"] = (
        frame["Point_Forecast"] * 0.8
    )

    frame["P50"] = (
        frame["Point_Forecast"]
    )

    frame["P90"] = (
        frame["Point_Forecast"] * 1.2
    )

    store = ForecastArtifactStore(

        tmp_path,

        "baseline",
    )

    store.write_frame(

        BASELINE_ARTIFACT,

        frame,
    )

    manifest = store.publish({

        "run_id":
            "baseline",

        "status":
            "completed_provisional",

        "ready_for_production":
            False,

        "upstream_runs": {

            "cleaning":
                "ws1",

            "anomalies":
                "ws2",

            "features":
                "ws3",

            "backtesting":
                "ws4",
        },
    })

    return {

        "root":
            tmp_path,

        "manifest":
            manifest,

        "service":
            ProcurementService(
                tmp_path
            ),
    }


def payload(**changes):

    return {

        "name":
            "November procurement",

        "planning_date":
            "2026-11-21",

        "source": {

            "kind":
                "baseline",

            "baseline_run_id":
                "baseline",
        },

        "records": [{

            "inventory": {

                "sku": "A",

                "region": "India",

                "as_of": "2026-11-21",

                "on_hand": 1200,

                "on_order": 400,

                "backorders": 100,
            },

            "supplier": {

                "lead_time_days": 20,

                "review_days": 10,

                "minimum_order_quantity": 500,

                "pack_size": 100,

                "unit_cost": 50,

                "currency": "INR",
            },

            "safety_stock": {

                "method": "manual",

                "manual_units": 300,

                "evidence_reference":
                    "Synthetic buffer",
            },
        }],

        "input_reference":
            "Synthetic inventory snapshot",

        "allow_provisional":
            True,

        "compare_with_baseline":
            True,

        **changes,
    }


@pytest.fixture
def scenario(workspace):

    return ScenarioService(

        workspace["root"]

    ).run({

        "name":
            "Demand expansion",

        "baseline_run_id":
            "baseline",

        "allow_provisional":
            True,

        "shocks": [{

            "shock_id":
                "expansion",

            "name":
                "Demand growth",

            "percentage":
                20,

            "scope":
                {},

            "rationale":
                "Synthetic demand scenario",
        }],
    })


def test_missing_baseline(tmp_path):

    service = ProcurementService(
        tmp_path
    )

    with pytest.raises(
        ProcurementUnavailable
    ):

        service.dimensions()


def test_baseline_dimensions(workspace):

    result = workspace[
        "service"
    ].dimensions()

    assert result["run_id"] == "baseline"

    assert result["series"] == [{

        "SKU_ID": "A",

        "Region": "India",
    }]


def test_baseline_procurement(workspace):

    result = workspace["service"].run(
        payload()
    )

    assert result["status"] == "completed"

    assert result["summary"][
        "complete_recommended_units"
    ] == 3800

    assert not result["production_ready"]


def test_provisional_permission(workspace):

    with pytest.raises(
        ProcurementUnavailable
    ):

        workspace["service"].run(

            payload(
                allow_provisional=False
            )
        )


def test_scenario_procurement(
    workspace,
    scenario,
):

    result = workspace["service"].run(

        payload(

            source={

                "kind": "direct_scenario",

                "baseline_run_id": "baseline",

                "scenario_id":
                    scenario["scenario_id"],
            }
        )
    )

    assert result["summary"][
        "complete_recommended_units"
    ] == 4800

    assert result["comparison_summary"][
        "complete_delta_order_units"
    ] == 1000

    assert result["comparison_summary"][
        "known_delta_cost_by_currency"
    ]["INR"] == 50000


def test_scenario_method_mismatch(
    workspace,
    scenario,
):

    with pytest.raises(
        ValueError,
        match="method",
    ):

        workspace["service"].run(

            payload(

                source={

                    "kind": "macro_scenario",

                    "baseline_run_id": "baseline",

                    "scenario_id":
                        scenario["scenario_id"],
                }
            )
        )


def test_saved_plan_retrieval(workspace):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    restored = service.get(
        result["plan_id"]
    )

    assert restored["summary"] == (
        result["summary"]
    )

    assert restored["baseline_is_latest"]


def test_priority_filter(workspace):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    high = service.results(

        result["plan_id"],

        priority="high",
    )

    normal = service.results(

        result["plan_id"],

        priority="normal",
    )

    assert high["total"] == 1

    assert normal["total"] == 0


def test_missing_comparison_report(workspace):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    with pytest.raises(FileNotFoundError):

        service.results(

            result["plan_id"],

            report="comparison",
        )


def test_saved_comparison(
    workspace,
    scenario,
):

    service = workspace["service"]

    result = service.run(

        payload(

            source={

                "kind": "direct_scenario",

                "baseline_run_id": "baseline",

                "scenario_id":
                    scenario["scenario_id"],
            }
        )
    )

    report = service.results(

        result["plan_id"],

        report="comparison",
    )

    assert report["items"][0][
        "delta_order_units"
    ] == 1000


def test_baseline_manifest_immutable(workspace):

    workspace["service"].run(
        payload()
    )

    assert read_forecast_manifest(

        workspace["root"]

    ) == workspace["manifest"]


def test_unknown_series(workspace):

    source = payload()

    source["records"][0]["inventory"][
        "sku"
    ] = "UNKNOWN"

    result = workspace["service"].run(
        source
    )

    assert result["summary"][
        "complete_recommended_units"
    ] is None


def test_tampered_forecast_rejected(workspace):

    metadata = workspace["manifest"][
        "artifacts"
    ][BASELINE_ARTIFACT]

    path = (

        workspace["root"]

        / metadata["path"]
    )

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(ValueError):

        workspace["service"].run(
            payload()
        )


def test_tampered_plan_rejected(workspace):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    path = (

        workspace["root"]

        / "procurement"

        / result["artifacts"][
            "recommendations.parquet"
        ]["path"]
    )

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(ValueError):

        service.results(
            result["plan_id"]
        )


def test_api_execution(
    workspace,
    monkeypatch,
):

    monkeypatch.setattr(

        procurement,

        "procurement_service",

        workspace["service"],
    )

    app = FastAPI()

    app.include_router(

        procurement.router,

        prefix="/api/v1",
    )

    client = TestClient(app)

    baseline = client.get(

        "/api/v1/procurement/baseline"
    )

    assert baseline.status_code == 200

    response = client.post(

        "/api/v1/procurement/run",

        json=payload(),
    )

    assert response.status_code == 200, (
        response.text
    )

    result = response.json()

    identifier = result["plan_id"]

    report = client.get(

        f"/api/v1/procurement/{identifier}"
    )

    assert report.status_code == 200

    rows = client.get(

        f"/api/v1/procurement/{identifier}/results"
    )

    assert rows.status_code == 200

    assert rows.json()["total"] == 1

    print("\nPROCUREMENT PLAN SUMMARY")

    print(result["summary"])

    print("\nRECOMMENDATIONS")

    print(

        pd.DataFrame(
            rows.json()["items"]
        ).to_string(index=False)
    )

    print("\nPROCUREMENT API SMOKE TEST PASSED")
