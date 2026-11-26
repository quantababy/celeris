
import numpy as np
import pandas as pd
import pytest

from app.pipeline.features.builder import (
    AdvancedFeatureBuilder,
)

from app.pipeline.forecasting.final import (
    FinalForecastEngine,
)

from app.pipeline.forecasting.submission import (
    SubmissionBuilder,
)

from app.pipeline.reconciliation.validation import (
    validate_aggregate_report,
)

from test_rolling_backtesting import (
    ORIGINS,
    history,
    config,
    workspace,
    loader,
    results,
)


@pytest.fixture(scope="module")
def final_workspace(
    history,
    loader,
    config,
    results,
):

    master = pd.DataFrame({

        "SKU_ID": [
            "TREND",
            "SEASONAL",
            "INTERMITTENT",
        ],

        "Launch_Date": [
            "2019-01-01"
        ] * 3,

        "Product_Family": [
            "Brakes"
        ] * 3,
    })

    origin = pd.Timestamp(
        "2026-10-01"
    )

    keys = pd.DataFrame([

        {
            "Date": date,

            "SKU_ID": sku,

            "Region": "India",
        }

        for sku in [
            "TREND",
            "SEASONAL",
            "INTERMITTENT",
        ]

        for date in pd.date_range(

            "2026-11-01",

            periods=19,

            freq="MS",
        )
    ])

    builder = AdvancedFeatureBuilder()

    inference = builder.inference(
        history,

        master,

        keys,

        origin=origin,
    )

    registry = loader.registry()

    training = loader.training(
        origin,

        registry=registry,
    )

    configuration = {

        **config,

        "probabilistic": {

            "quantile_model": {
                "n_estimators": 20,

                "min_child_samples": 5,
            },

            "residuals": {
                "minimum_observations": 12,

                "minimum_origins": 2,
            },
        },
    }

    engine = FinalForecastEngine(
        config=configuration
    )

    output = engine.run(

        training=training,

        inference=inference,

        history=history,

        historical_predictions=(
            results["predictions"]
        ),

        registry=registry,
    )

    return keys, output


def test_final_forecast_rows(
    final_workspace,
):

    keys, output = final_workspace

    assert len(keys) == 57

    assert len(
        output["forecasts"]
    ) == 57


def test_final_candidate_rows(
    final_workspace,
):

    _, output = final_workspace

    assert len(
        output["candidates"]
    ) == 57 * 11


def test_final_window(
    final_workspace,
):

    _, output = final_workspace

    forecasts = output["forecasts"]

    assert forecasts[
        "Target_Date"
    ].min() == pd.Timestamp(
        "2026-11-01"
    )

    assert forecasts[
        "Target_Date"
    ].max() == pd.Timestamp(
        "2028-05-01"
    )


def test_complete_point_forecasts(
    final_workspace,
):

    _, output = final_workspace

    forecasts = output["forecasts"]

    assert forecasts[
        "Point_Forecast"
    ].notna().all()

    assert forecasts[
        "Point_Forecast"
    ].ge(0).all()


def test_final_quantile_order(
    final_workspace,
):

    _, output = final_workspace

    values = output["forecasts"][
        ["P10", "P50", "P90"]
    ].to_numpy(dtype=float)

    assert np.isfinite(values).all()

    assert (values >= 0).all()

    assert (
        np.diff(values, axis=1) >= 0
    ).all()


def test_final_hierarchy_coherence(
    final_workspace,
):

    _, output = final_workspace

    assert validate_aggregate_report(

        output["forecasts"],

        output["aggregates"],
    )


def test_final_submission(
    final_workspace,
    tmp_path,
):

    keys, output = final_workspace

    builder = SubmissionBuilder(
        expected_rows=57
    )

    submission = builder.build(
        keys,

        output["forecasts"],
    )

    report = builder.validate(
        submission,
        keys,
    )

    assert report["valid"]

    assert report["rows"] == 57

    path = builder.write(
        submission,
        keys,

        tmp_path / "submission.csv",
    )

    assert path.exists()


def test_production_gate_remains_closed(
    final_workspace,
):

    _, output = final_workspace

    assert not output[
        "summary"
    ]["production_ready"]


def test_final_forecast_report(
    final_workspace,
):

    keys, output = final_workspace

    forecasts = output["forecasts"]

    aggregates = output["aggregates"]

    print("\nFINAL FORECAST SUMMARY")

    print(output["summary"])

    print("\nFIRST FORECAST MONTH")

    first = forecasts.loc[
        forecasts["Horizon"].eq(1)
    ]

    print(
        first[
            [
                "SKU_ID",
                "Point_Forecast",
                "P10",
                "P50",
                "P90",
                "Selected_Model",
                "Quantile_Method",
            ]
        ].round(4).to_string(
            index=False
        )
    )

    print("\nPORTFOLIO MONTHLY FORECASTS")

    portfolio = aggregates.loc[
        aggregates["Level"].eq("portfolio"),
        [
            "Target_Date",
            "Point_Forecast",
            "Coverage",
        ],
    ].copy()

    portfolio["Point_Forecast"] = (
        portfolio["Point_Forecast"].round(4)
    )

    portfolio["Coverage"] = (
        portfolio["Coverage"].round(4)
    )

    print(
        portfolio.to_string(index=False)
    )

    submission = SubmissionBuilder(
        expected_rows=len(keys)
    ).build(

        keys,

        forecasts,
    )

    print("\nSUBMISSION PREVIEW")

    print(
        submission.head(10).to_string(
            index=False
        )
    )

    print(
        "\nFINAL FORECASTING SMOKE TEST PASSED"
    )
