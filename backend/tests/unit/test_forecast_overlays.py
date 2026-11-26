
import pandas as pd
import pytest

from app.pipeline.forecasting.overlays import (
    EventOverlayEngine,
)

from test_forecast_constraints import (
    forecasts,
)


def events():

    return pd.DataFrame({

        "Event_ID": ["EVENT_001"],

        "SKU_ID": ["A"],

        "Region": ["India"],

        "Start_Date": [
            "2026-11-01"
        ],

        "End_Date": [
            "2026-12-01"
        ],

        "Available_Date": [
            "2026-09-01"
        ],

        "Multiplier": [1.5],

        "Approved": [True],

        "Already_In_Model": [False],
    })


def engine():

    return EventOverlayEngine(
        contracts_confirmed=True,

        allow_reviewed_overlays=True,
    )


def test_reviewed_overlay():

    result = engine().apply(
        forecasts(),
        events(),
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 150

    assert result.iloc[0][
        "P90"
    ] == 195


def test_unverified_events_disabled():

    result = EventOverlayEngine().apply(
        forecasts(),
        events(),
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 100


def test_future_event_excluded():

    source = events()

    source["Available_Date"] = (
        "2026-12-01"
    )

    result = engine().apply(
        forecasts(),
        source,
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 100


def test_wrong_region_excluded():

    source = events()

    source["Region"] = "Europe"

    result = engine().apply(
        forecasts(),
        source,
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 100


def test_unapproved_event_excluded():

    source = events()

    source["Approved"] = False

    result = engine().apply(
        forecasts(),
        source,
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 100


def test_no_double_counting():

    source = events()

    source["Already_In_Model"] = True

    result = engine().apply(
        forecasts(),
        source,
    )

    assert result.iloc[0][
        "Point_Forecast"
    ] == 100


def test_overlapping_events_rejected():

    source = events()

    second = source.copy()

    second["Event_ID"] = "EVENT_002"

    combined = pd.concat(
        [source, second],
        ignore_index=True,
    )

    with pytest.raises(ValueError):

        engine().apply(
            forecasts(),
            combined,
        )


def test_invalid_multiplier_rejected():

    source = events()

    source["Multiplier"] = 50

    with pytest.raises(ValueError):

        engine().apply(
            forecasts(),
            source,
        )
