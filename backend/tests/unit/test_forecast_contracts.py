
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.contracts import (
    ForecastHistory,
    prepare_forecast_keys,
    validate_predictions,
)


def history():

    return pd.DataFrame({
        "Date": [
            "2026-01-01",
            "2026-03-01",
            "2026-04-01",
        ],

        "SKU_ID": ["A"] * 3,

        "Region": ["India"] * 3,

        "Demand_Unconstrained": [
            100, 120, 999999
        ],

        "demand_method": [
            "observed_proxy"
        ] * 3,

        "row_status": [
            "observed"
        ] * 3,
    })


def keys():

    return pd.DataFrame({
        "Origin": ["2026-10-01"],

        "Target_Date": ["2026-11-01"],

        "SKU_ID": ["A"],

        "Region": ["India"],

        "Horizon": [1],
    })


def test_future_history_excluded():

    result = ForecastHistory(
        history()
    ).at(
        "A",
        "India",
        "2026-03-01",
    )

    assert result.iloc[-1] == 120

    assert len(result) == 3

    assert 999999 not in result.values


def test_missing_calendar_month():

    result = ForecastHistory(
        history()
    ).at(
        "A",
        "India",
        "2026-03-01",
    )

    assert pd.isna(
        result.loc["2026-02-01"]
    )


def test_publication_delay():

    result = ForecastHistory(
        history()
    ).at(
        "A",
        "India",
        "2026-03-01",

        publication_delay_months=1,
    )

    assert len(result) == 2

    assert pd.isna(
        result.iloc[-1]
    )


def test_unknown_series():

    result = ForecastHistory(
        history()
    ).at(
        "UNKNOWN",
        "India",
        "2026-03-01",
    )

    assert result.empty


def test_valid_forecast_keys():

    result = prepare_forecast_keys(
        keys()
    )

    assert result.iloc[0][
        "Horizon"
    ] == 1


def test_incorrect_horizon():

    source = keys()

    source["Horizon"] = 5

    with pytest.raises(ValueError):

        prepare_forecast_keys(source)


def test_duplicate_forecast_keys():

    source = pd.concat(
        [keys(), keys()],
        ignore_index=True,
    )

    with pytest.raises(ValueError):

        prepare_forecast_keys(source)


def test_negative_prediction_rejected():

    source = keys()

    source["Model"] = "naive"
    source["Method"] = "naive"
    source["Prediction"] = -10

    with pytest.raises(ValueError):

        validate_predictions(source)


def test_unavailable_prediction_allowed():

    source = keys()

    source["Model"] = "naive"
    source["Method"] = "unavailable"
    source["Prediction"] = np.nan

    validate_predictions(source)


def test_silent_missing_prediction_rejected():

    source = keys()

    source["Model"] = "naive"
    source["Method"] = "naive"
    source["Prediction"] = np.nan

    with pytest.raises(ValueError):

        validate_predictions(source)
