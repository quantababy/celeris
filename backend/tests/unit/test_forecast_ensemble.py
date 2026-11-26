
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.ensemble import (
    ForecastEnsemble,
)


def fixture():

    return pd.DataFrame({
        "Origin": pd.to_datetime([
            "2026-10-01"
        ] * 3),

        "Target_Date": pd.to_datetime([
            "2026-11-01"
        ] * 3),

        "SKU_ID": ["A"] * 3,

        "Region": ["India"] * 3,

        "Horizon": [1] * 3,

        "Model": [
            "naive",
            "seasonal_naive",
            "lightgbm_tweedie",
        ],

        "Prediction": [
            100, 120, 140
        ],

        "Method": [
            "naive",
            "seasonal_naive",
            "lightgbm_tweedie",
        ],
    })


def test_equal_weight_ensemble():

    engine = ForecastEnsemble({
        "naive": 1,
        "seasonal_naive": 1,
        "lightgbm_tweedie": 1,
    })

    result = engine.predict(
        fixture()
    )

    assert result.iloc[0][
        "Prediction"
    ] == 120


def test_weighted_ensemble():

    engine = ForecastEnsemble({
        "naive": 1,
        "lightgbm_tweedie": 3,
    })

    result = engine.predict(
        fixture()
    )

    assert result.iloc[0][
        "Prediction"
    ] == pytest.approx(130)


def test_missing_model_renormalized():

    source = fixture()

    source.loc[
        2, "Prediction"
    ] = np.nan

    source.loc[
        2, "Method"
    ] = "unavailable"

    engine = ForecastEnsemble({
        "naive": 1,
        "seasonal_naive": 1,
        "lightgbm_tweedie": 1,
    })

    result = engine.predict(source)

    assert result.iloc[0][
        "Prediction"
    ] == 110


def test_insufficient_models():

    engine = ForecastEnsemble({
        "naive": 1,
        "unknown_model": 1,
    })

    result = engine.predict(
        fixture()
    )

    assert pd.isna(
        result.iloc[0]["Prediction"]
    )


def test_invalid_weights():

    with pytest.raises(ValueError):

        ForecastEnsemble({
            "naive": -1,
        })


def test_contributor_provenance():

    engine = ForecastEnsemble({
        "naive": 1,
        "seasonal_naive": 1,
    })

    result = engine.predict(
        fixture()
    )

    assert result.iloc[0][
        "Contributing_Model_Count"
    ] == 2
