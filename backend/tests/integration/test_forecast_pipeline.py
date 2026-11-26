
import pandas as pd
import pytest

from app.pipeline.forecasting.artifacts import (
    ForecastArtifactStore,
    read_forecast_manifest,
)

from app.pipeline.forecasting.runner import (
    ForecastRunner,
    verify_lineage,
    final_inference_name,
)

from app.services.forecast_service import (
    ForecastService,
)

from test_final_forecasting import (
    final_workspace,
)

from test_rolling_backtesting import (
    history,
    config,
    workspace,
    loader,
    results,
)


@pytest.fixture(scope="module")
def stored_forecasts(
    tmp_path_factory,
    final_workspace,
    results,
):

    root = tmp_path_factory.mktemp(
        "forecast_artifacts"
    )

    _, output = final_workspace

    store = ForecastArtifactStore(
        root,
        "synthetic_final",
    )

    store.write_frame(

        "forecasts/forecast_p10_p50_p90.parquet",

        output["forecasts"],
    )

    store.write_frame(

        "forecasts/forecast_hierarchy.parquet",

        output["aggregates"],
    )

    metrics = results[
        "metrics"
    ]["holdout"].copy()

    metrics["Report_Level"] = "holdout"

    store.write_frame(

        "forecasts/backtest_metrics.parquet",

        metrics,
    )

    store.publish({

        "run_id": "synthetic_final",

        "stage": "WS4_FINAL",

        "status": "completed_provisional",

        "ready_for_production": False,

        "summary": output["summary"],
    })

    return root


def test_missing_upstream(tmp_path):

    result = ForecastRunner(
        output_dir=tmp_path
    ).run()

    assert result["status"] == (
        "awaiting_upstream"
    )

    assert not result["artifacts"]


def test_manifest_persistence(
    stored_forecasts,
):

    result = read_forecast_manifest(
        stored_forecasts
    )

    assert result["run_id"] == (
        "synthetic_final"
    )


def test_forecast_pagination(
    stored_forecasts,
):

    service = ForecastService(
        stored_forecasts
    )

    result = service.forecasts(
        limit=10,
    )

    assert result["total"] == 57

    assert len(result["items"]) == 10


def test_sku_filter(
    stored_forecasts,
):

    result = ForecastService(
        stored_forecasts
    ).forecasts(
        sku="TREND",
    )

    assert result["total"] == 19


def test_single_series_quantiles(
    stored_forecasts,
):

    rows = ForecastService(
        stored_forecasts
    ).series(

        sku="TREND",

        region="India",
    )

    assert len(rows) == 19

    assert all(

        row["P10"] is not None

        and row["P90"] is not None

        for row in rows
    )


def test_aggregate_quantiles_not_fabricated(
    stored_forecasts,
):

    rows = ForecastService(
        stored_forecasts
    ).series()

    assert len(rows) == 19

    assert all(

        row["P10"] is None

        and row["P90"] is None

        for row in rows
    )


def test_portfolio_hierarchy(
    stored_forecasts,
):

    result = ForecastService(
        stored_forecasts
    ).hierarchy()

    assert len(result) == 19


def test_backtest_metrics(
    stored_forecasts,
):

    result = ForecastService(
        stored_forecasts
    ).metrics()

    assert len(result) == 13


def test_forecast_dimensions(
    stored_forecasts,
):

    result = ForecastService(
        stored_forecasts
    ).dimensions()

    assert len(result["SKU_ID"]) == 3


def test_stale_run_rejected(
    stored_forecasts,
):

    with pytest.raises(ValueError):

        ForecastService(
            stored_forecasts
        ).forecasts(
            run_id="previous_run"
        )


def test_valid_lineage():

    cleaning = {

        "run_id": "cleaning",

        "status": "completed_provisional",
    }

    anomalies = {

        "run_id": "anomalies",

        "status": "completed_provisional",

        "upstream_run_id": "cleaning",
    }

    features = {

        "run_id": "features",

        "status": "completed_provisional",

        "upstream_run_id": "anomalies",

        "cleaning_run_id": "cleaning",
    }

    backtests = {

        "run_id": "backtests",

        "status": "completed_provisional",

        "upstream_run_id": "features",
    }

    assert verify_lineage(

        cleaning,

        anomalies,

        features,

        backtests,
    )


def test_invalid_lineage():

    with pytest.raises(ValueError):

        verify_lineage(

            {
                "run_id": "a",

                "status": "completed",
            },

            {
                "run_id": "b",

                "status": "completed",

                "upstream_run_id": "wrong",
            },

            {
                "run_id": "c",

                "status": "completed",

                "upstream_run_id": "b",

                "cleaning_run_id": "a",
            },

            {
                "run_id": "d",

                "status": "completed",

                "upstream_run_id": "c",
            },
        )


def test_final_inference_discovery():

    result = final_inference_name({

        "artifacts": {

            "features/final_inference.parquet": {},

            "features/backtests/2023-03/inference.parquet": {},
        }
    })

    assert result == (
        "features/final_inference.parquet"
    )


def test_ambiguous_inference_rejected():

    with pytest.raises(ValueError):

        final_inference_name({

            "artifacts": {

                "features/a_inference.parquet": {},

                "features/b_inference.parquet": {},
            }
        })
