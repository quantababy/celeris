
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.ensemble import (
    ForecastEnsemble,
)

from app.pipeline.simulation.frozen_ensemble import (
    FrozenEnsemble,
)


@pytest.fixture
def candidates():

    base = pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.Timestamp(
            "2026-11-01"
        ),

        "SKU_ID": "A",

        "Region": "India",

        "Horizon": 1,

        "Model": [
            "seasonal_naive",
            "lightgbm_tweedie",
        ],

        "Prediction": [
            100.0,
            200.0,
        ],

        "Method": "synthetic",
    })

    ensemble = ForecastEnsemble(

        weights={
            "seasonal_naive": 1,
            "lightgbm_tweedie": 3,
        },

    ).predict(base)

    return pd.concat(

        [base, ensemble],

        ignore_index=True,
    )


@pytest.fixture
def engine():

    return FrozenEnsemble(

        weights={
            "seasonal_naive": 1,
            "lightgbm_tweedie": 3,
        },
    )


def test_baseline_ensemble(
    candidates,
    engine,
):

    result, parity = engine.reconstruct(

        candidates,

        candidates.copy(),
    )

    assert parity["passed"]

    assert result.iloc[0][
        "Prediction"
    ] == 175


def test_weighted_scenario(
    candidates,
    engine,
):

    scenario = candidates.copy()

    scenario.loc[
        scenario["Model"].eq(
            "lightgbm_tweedie"
        ),

        "Prediction",
    ] = 240

    result, _ = engine.reconstruct(

        candidates,

        scenario,
    )

    assert result.iloc[0][
        "Prediction"
    ] == pytest.approx(205)


def test_constituent_availability_change(
    candidates,
    engine,
):

    scenario = candidates.copy()

    mask = scenario["Model"].eq(
        "lightgbm_tweedie"
    )

    scenario.loc[
        mask,
        "Prediction",
    ] = np.nan

    scenario.loc[
        mask,
        "Method",
    ] = "unavailable"

    with pytest.raises(
        ValueError,
        match="availability",
    ):

        engine.reconstruct(

            candidates,

            scenario,
        )


def test_wrong_weights(
    candidates,
):

    engine = FrozenEnsemble(

        weights={
            "seasonal_naive": 1,
            "lightgbm_tweedie": 1,
        },
    )

    with pytest.raises(ValueError):

        engine.reconstruct(

            candidates,

            candidates.copy(),
        )


def test_missing_constituent(
    candidates,
    engine,
):

    scenario = candidates.iloc[1:].copy()

    with pytest.raises(AssertionError):

        engine.reconstruct(

            candidates,

            scenario,
        )


def test_missing_reference_ensemble(
    candidates,
    engine,
):

    frame = candidates.loc[
        candidates["Model"].ne(
            "ensemble"
        )
    ]

    with pytest.raises(
        ValueError,
        match="ensemble missing",
    ):

        engine.reconstruct(
            frame,
            frame.copy(),
        )


def test_original_candidates_immutable(
    candidates,
    engine,
):

    original = candidates.copy(
        deep=True
    )

    engine.reconstruct(

        candidates,

        candidates.copy(),
    )

    pd.testing.assert_frame_equal(

        candidates,

        original,
    )
