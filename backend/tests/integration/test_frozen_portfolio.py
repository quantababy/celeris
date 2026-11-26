
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.training import (
    MLForecastEngine,
)

from app.pipeline.forecasting.artifacts import (
    ForecastArtifactStore,
)

from app.pipeline.forecasting.ensemble import (
    ForecastEnsemble,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)

from app.pipeline.simulation.model_registry import (
    FrozenModelRegistry,
)

from app.pipeline.simulation.frozen_portfolio import (
    FrozenPortfolio,
)


@pytest.fixture
def fitted():

    dates = pd.date_range(

        "2019-01-01",

        periods=80,

        freq="MS",
    )

    values = np.linspace(
        50,
        150,
        len(dates),
    )

    training = pd.DataFrame({

        "Origin": dates,

        "Target_Date": dates
            + pd.DateOffset(months=1),

        "Horizon": 1,

        "SKU_ID": "A",

        "Region": "India",

        "history_cutoff": dates,

        "Target_Available_Date": dates
            + pd.DateOffset(months=1),

        "dataset_role": "training",

        "Product_Family": "Brakes",

        "lag_1": 100.0,

        "rolling_12_count": 12,

        "macro_ipi_target_value":
            values,

        "Target": 3 * values,
    })

    config = {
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
        config=config
    ).fit(

        training,

        as_of="2026-10-01",
    )

    inference = pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.to_datetime([
            "2026-11-01",
            "2026-12-01",
        ]),

        "Horizon": [1, 2],

        "SKU_ID": "A",

        "Region": "India",

        "history_cutoff": pd.Timestamp(
            "2026-10-01"
        ),

        "dataset_role": "inference",

        "Product_Family": "Brakes",

        "lag_1": 100.0,

        "rolling_12_count": 12,

        "macro_ipi_target_value": [
            100.0, 110.0,
        ],
    })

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

        **config["machine_learning"][
            "ensemble"
        ]

    ).predict(candidates)

    candidates = pd.concat(

        [candidates, ensemble],

        ignore_index=True,
    )

    baseline = inference[
        FORECAST_KEYS
    ].copy()

    baseline["Product_Family"] = (
        "Brakes"
    )

    baseline["Selected_Model"] = (
        "ensemble"
    )

    baseline = baseline.merge(

        ensemble[
            FORECAST_KEYS + ["Prediction"]
        ].rename(

            columns={
                "Prediction":
                    "Point_Forecast",
            }
        ),

        on=FORECAST_KEYS,

        validate="one_to_one",
    )

    baseline["Event_Multiplier"] = 1.0

    baseline["Lifecycle_Fixed_Zero"] = False

    return (
        engine,
        inference,
        candidates,
        baseline,
    )


@pytest.fixture
def bundle(
    tmp_path,
    fitted,
):

    engine, _, _, _ = fitted

    store = ForecastArtifactStore(

        tmp_path,

        "synthetic_forecast",
    )

    registry = FrozenModelRegistry.persist(

        store,

        engine,

        forecast_run_id="synthetic_forecast",
    )

    manifest = store.publish({
        "run_id": "synthetic_forecast",

        "status":
            "completed_provisional",

        "ready_for_production": False,
    })

    return manifest, registry


def test_registry_restoration(
    tmp_path,
    bundle,
):

    manifest, registry = bundle

    restored, metadata = (
        FrozenModelRegistry.restore(

            tmp_path,

            manifest,
        )
    )

    assert restored.fitted

    assert registry == metadata


def test_registry_forecast_lineage(
    tmp_path,
    bundle,
):

    manifest, _ = bundle

    changed = {

        **manifest,

        "run_id": "different_forecast",
    }

    with pytest.raises(
        ValueError,
        match="lineage",
    ):

        FrozenModelRegistry.restore(

            tmp_path,

            changed,
        )


def test_registry_tampering(
    tmp_path,
    bundle,
):

    manifest, registry = bundle

    name = (
        f"models/{registry['model_run_id']}"
        "/manifest.json"
    )

    path = tmp_path / manifest[
        "artifacts"
    ][name]["path"]

    with path.open(
        "a",
        encoding="utf-8",
    ) as file:

        file.write("\n ")

    with pytest.raises(ValueError):

        FrozenModelRegistry.restore(

            tmp_path,

            manifest,
        )


def test_full_frozen_portfolio(
    tmp_path,
    fitted,
    bundle,
):

    manifest, _ = bundle

    _, features, candidates, baseline = (
        fitted
    )

    restored, _ = (
        FrozenModelRegistry.restore(

            tmp_path,

            manifest,
        )
    )

    portfolio = FrozenPortfolio(

        restored,

        mutable_features={
            "macro_ipi_target_value",
        },
    )

    output = portfolio.run(

        features,

        features.copy(),

        candidates,

        baseline,
    )

    assert output["ml_parity"]["passed"]

    assert output["ensemble_parity"]["passed"]

    assert output["summary"][
        "delta_units"
    ] == pytest.approx(0)


def test_macro_response(
    tmp_path,
    fitted,
    bundle,
):

    manifest, _ = bundle

    _, features, candidates, baseline = (
        fitted
    )

    restored, _ = (
        FrozenModelRegistry.restore(

            tmp_path,

            manifest,
        )
    )

    portfolio = FrozenPortfolio(

        restored,

        mutable_features={
            "macro_ipi_target_value",
        },
    )

    scenario = features.copy()

    scenario[
        "macro_ipi_target_value"
    ] += 10

    output = portfolio.run(

        features,

        scenario,

        candidates,

        baseline,
    )

    assert output["summary"][
        "delta_units"
    ] > 0

    assert output["records"][
        "Scenario_P90"
    ].isna().all()


def test_event_multiplier_response(
    tmp_path,
    fitted,
    bundle,
):

    manifest, _ = bundle

    _, features, candidates, baseline = (
        fitted
    )

    restored, _ = (
        FrozenModelRegistry.restore(

            tmp_path,

            manifest,
        )
    )

    portfolio = FrozenPortfolio(

        restored,

        mutable_features={
            "macro_ipi_target_value",
        },
    )

    scenario = features.copy()

    scenario[
        "macro_ipi_target_value"
    ] += 10

    original = portfolio.run(

        features,

        scenario,

        candidates,

        baseline,
    )

    adjusted = baseline.copy()

    adjusted["Event_Multiplier"] = 1.5

    adjusted["Point_Forecast"] *= 1.5

    output = portfolio.run(

        features,

        scenario,

        candidates,

        adjusted,
    )

    assert output["summary"][
        "delta_units"
    ] == pytest.approx(

        original["summary"][
            "delta_units"
        ] * 1.5
    )


def test_final_structural_zero(
    tmp_path,
    fitted,
    bundle,
):

    manifest, _ = bundle

    _, features, candidates, baseline = (
        fitted
    )

    restored, _ = (
        FrozenModelRegistry.restore(

            tmp_path,

            manifest,
        )
    )

    portfolio = FrozenPortfolio(

        restored,

        mutable_features={
            "macro_ipi_target_value",
        },
    )

    scenario = features.copy()

    scenario[
        "macro_ipi_target_value"
    ] += 10

    baseline.loc[
        0,
        "Point_Forecast",
    ] = 0.0

    baseline.loc[
        0,
        "Lifecycle_Fixed_Zero",
    ] = True

    output = portfolio.run(

        features,

        scenario,

        candidates,

        baseline,
    )

    assert output["records"].iloc[0][
        "Scenario_Units"
    ] == 0


def test_frozen_portfolio_smoke(
    tmp_path,
    fitted,
    bundle,
):

    manifest, _ = bundle

    _, features, candidates, baseline = (
        fitted
    )

    restored, _ = (
        FrozenModelRegistry.restore(

            tmp_path,

            manifest,
        )
    )

    portfolio = FrozenPortfolio(

        restored,

        mutable_features={
            "macro_ipi_target_value",
        },
    )

    for shock in [
        -20, -10, 0, 10, 20
    ]:

        scenario = features.copy()

        scenario[
            "macro_ipi_target_value"
        ] *= 1 + shock / 100

        output = portfolio.run(

            features,

            scenario,

            candidates,

            baseline,
        )

        print({

            "shock_pct": shock,

            "baseline_units":
                output["summary"][
                    "baseline_units"
                ],

            "scenario_units":
                output["summary"][
                    "scenario_units"
                ],

            "delta_units":
                output["summary"][
                    "delta_units"
                ],

            "ml_parity":
                output["ml_parity"][
                    "passed"
                ],

            "ensemble_parity":
                output["ensemble_parity"][
                    "passed"
                ],
        })

        if shock == 0:

            assert output["summary"][
                "delta_units"
            ] == pytest.approx(0)

    print(
        "\nFROZEN PORTFOLIO SMOKE TEST PASSED"
    )
