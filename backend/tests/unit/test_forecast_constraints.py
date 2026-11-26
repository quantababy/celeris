
import pandas as pd

from app.pipeline.forecasting.constraints import (
    LifecycleConstraints,
)


def forecasts():

    return pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.Timestamp(
            "2026-11-01"
        ),

        "Horizon": [1],

        "SKU_ID": ["A"],

        "Region": ["India"],

        "Point_Forecast": [100.0],

        "P10": [80.0],

        "P50": [90.0],

        "P90": [130.0],

        "Point_Method": [
            "selected_seasonal_naive"
        ],

        "Quantile_Method": [
            "empirical_residual"
        ],

        "Zero_Probability": [0.1],
    })


def master():

    return pd.DataFrame({

        "SKU_ID": ["A"],

        "Launch_Date": [
            "2020-01-01"
        ],

        "EOL_Date": [
            "2026-10-01"
        ],

        "Available_Date": [
            "2026-01-01"
        ],
    })


def test_unverified_contract_preserved():

    result = LifecycleConstraints().apply(
        forecasts(),
        master(),
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 100


def test_verified_eol_zero():

    engine = LifecycleConstraints(

        contracts_confirmed=True,

        enforce_post_eol_zero=True,
    )

    result = engine.apply(
        forecasts(),
        master(),
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 0

    assert result.iloc[0][
        "P90"
    ] == 0

    assert result.iloc[0][
        "Zero_Probability"
    ] == 1


def test_future_lifecycle_excluded():

    metadata = master()

    metadata["Available_Date"] = (
        "2026-12-01"
    )

    result = LifecycleConstraints(

        contracts_confirmed=True,

        enforce_post_eol_zero=True,

    ).apply(

        forecasts(),

        metadata,
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 100


def test_eol_policy_disabled():

    result = LifecycleConstraints(
        contracts_confirmed=True,
    ).apply(
        forecasts(),
        master(),
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 100


def test_original_forecast_preserved():

    result = LifecycleConstraints(

        contracts_confirmed=True,

        enforce_post_eol_zero=True,

    ).apply(
        forecasts(),
        master(),
    )

    assert result.iloc[0][
        "Original_Point_Forecast"
    ] == 100


def test_verified_prelaunch_zero():

    metadata = master()

    metadata["Launch_Date"] = (
        "2027-01-01"
    )

    metadata["EOL_Date"] = None

    result = LifecycleConstraints(

        contracts_confirmed=True,

        enforce_prelaunch_zero=True,

    ).apply(
        forecasts(),
        metadata,
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 0
