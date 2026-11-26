
import lightgbm as lgb
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)

from app.pipeline.simulation.parity import (
    compare_predictions,
    require_parity,
)

from app.pipeline.simulation.rescoring import (
    FrozenRescorer,
)

from app.pipeline.simulation.macro_engine import (
    apply_frozen_policy,
)


@pytest.fixture
def features():

    return pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.to_datetime([
            "2026-11-01",
            "2026-12-01",
        ]),

        "SKU_ID": ["A", "A"],

        "Region": ["India", "India"],

        "Horizon": [1, 2],

        "macro_ipi": [100.0, 110.0],

        "lag_1": [100.0, 100.0],
    })


@pytest.fixture
def predictor():

    x = np.linspace(
        50,
        150,
        200,
    ).reshape(-1, 1)

    y = 3 * x.ravel()

    model = lgb.LGBMRegressor(

        n_estimators=100,

        learning_rate=0.1,

        min_child_samples=5,

        n_jobs=2,

        random_state=42,

        deterministic=True,

        force_col_wise=True,

        verbosity=-1,
    )

    model.fit(x, y)

    def predict(frame):

        values = model.booster_.predict(

            frame[
                ["macro_ipi"]
            ].to_numpy(
                dtype=np.float32
            )
        )

        output = frame[
            FORECAST_KEYS
        ].copy()

        output["Model"] = (
            "lightgbm_tweedie"
        )

        output["Prediction"] = np.maximum(
            values, 0
        )

        output["Method"] = (
            "synthetic_frozen_model"
        )

        return output

    return predict


@pytest.fixture
def engine(predictor):

    return FrozenRescorer(

        predict=predictor,

        supported_models={
            "lightgbm_tweedie"
        },

        mutable_features={
            "macro_ipi"
        },
    )


def test_exact_parity(
    features,
    predictor,
):

    reference = predictor(features)

    report = require_parity(

        reference,

        reference.copy(),
    )

    assert report["passed"]

    assert report[
        "maximum_absolute_error"
    ] == 0


def test_failed_parity(
    features,
    predictor,
):

    reference = predictor(features)

    changed = reference.copy()

    changed["Prediction"] += 5

    assert not compare_predictions(

        reference,

        changed,
    )["passed"]


def test_identity_rescoring(
    features,
    predictor,
    engine,
):

    result = engine.run(

        features,

        features.copy(),

        predictor(features),
    )

    assert result["parity"]["passed"]

    assert result[
        "changed_features"
    ] == []

    assert result["comparison"][
        "Delta_Units"
    ].eq(0).all()


def test_actual_model_sensitivity(
    features,
    predictor,
    engine,
):

    changed = features.copy()

    changed["macro_ipi"] += 10

    result = engine.run(

        features,

        changed,

        predictor(features),
    )

    assert result[
        "changed_features"
    ] == ["macro_ipi"]

    assert result["comparison"][
        "Delta_Units"
    ].gt(0).all()


def test_historical_feature_change_rejected(
    features,
    predictor,
    engine,
):

    changed = features.copy()

    changed["lag_1"] = 999

    with pytest.raises(AssertionError):

        engine.run(

            features,

            changed,

            predictor(features),
        )


def test_forecast_key_change_rejected(
    features,
    predictor,
    engine,
):

    changed = features.copy()

    changed["SKU_ID"] = "B"

    with pytest.raises(AssertionError):

        engine.run(

            features,

            changed,

            predictor(features),
        )


def test_schema_change_rejected(
    features,
    predictor,
    engine,
):

    changed = features.drop(
        columns="lag_1"
    )

    with pytest.raises(ValueError):

        engine.run(

            features,

            changed,

            predictor(features),
        )


def test_reference_mismatch_rejected(
    features,
    predictor,
    engine,
):

    reference = predictor(features)

    reference["Prediction"] += 100

    with pytest.raises(
        ValueError,
        match="parity",
    ):

        engine.run(

            features,

            features.copy(),

            reference,
        )


@pytest.fixture
def policy_baseline(features):

    output = features[
        FORECAST_KEYS
    ].copy()

    output["Point_Forecast"] = [
        100.0,
        200.0,
    ]

    output["Product_Family"] = (
        "Brakes"
    )

    output["Selected_Model"] = [
        "seasonal_naive",
        "lightgbm_tweedie",
    ]

    output["Lifecycle_Fixed_Zero"] = (
        False
    )

    return output


def model_response(features):

    output = features[
        FORECAST_KEYS
    ].copy()

    output["Model"] = (
        "lightgbm_tweedie"
    )

    output["Delta_Units"] = [
        10.0,
        30.0,
    ]

    return output


def test_frozen_selected_policy(
    features,
    policy_baseline,
):

    result = apply_frozen_policy(

        policy_baseline,

        model_response(features),
    )

    assert result["records"][
        "Scenario_Units"
    ].tolist() == [
        100.0,
        230.0,
    ]

    assert result["summary"][
        "delta_units"
    ] == 30


def test_unsupported_model_unknown(
    features,
    policy_baseline,
):

    policy_baseline.loc[
        1,
        "Selected_Model",
    ] = "unsupported_ensemble"

    result = apply_frozen_policy(

        policy_baseline,

        model_response(features),
    )

    assert result["summary"][
        "scenario_units"
    ] is None


def test_structural_zero_protection(
    features,
    policy_baseline,
):

    policy_baseline.loc[
        1,
        "Point_Forecast",
    ] = 0.0

    policy_baseline.loc[
        1,
        "Lifecycle_Fixed_Zero",
    ] = True

    result = apply_frozen_policy(

        policy_baseline,

        model_response(features),
    )

    assert result["records"].iloc[1][
        "Scenario_Units"
    ] == 0


def test_no_fabricated_uncertainty(
    features,
    policy_baseline,
):

    result = apply_frozen_policy(

        policy_baseline,

        model_response(features),
    )

    assert result["records"][
        "Scenario_P90"
    ].isna().all()
