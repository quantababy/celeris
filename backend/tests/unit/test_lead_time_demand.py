
import numpy as np
import pandas as pd
import pytest

from app.pipeline.procurement.lead_time_demand import (
    LeadTimeDemand,
)


@pytest.fixture
def forecasts():

    return pd.DataFrame({

        "Target_Date": pd.to_datetime([

            "2026-11-01",

            "2026-12-01",

            "2027-01-01",
        ]),

        "SKU_ID": "A",

        "Region": "India",

        "Point_Forecast": [

            3000.0,

            6200.0,

            3100.0,
        ],
    })


def test_single_month(forecasts):

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2026-11-01",

        10,
    )

    assert result["demand_units"] == 1000


def test_month_boundary(forecasts):

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2026-11-21",

        20,
    )

    assert result["demand_units"] == 3000

    assert len(result["segments"]) == 2


def test_three_months(forecasts):

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2026-11-21",

        50,
    )

    assert result["demand_units"] == 8100


def test_full_month(forecasts):

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2026-12-01",

        31,
    )

    assert result["demand_units"] == 6200


def test_missing_future_month(forecasts):

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2027-01-21",

        20,
    )

    assert result["known_days"] == 11

    assert result["unknown_days"] == 9

    assert result["demand_units"] is None

    assert result["known_demand_units"] == 1100


def test_missing_series(forecasts):

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "UNKNOWN", "India",

        "2026-11-01",

        10,
    )

    assert result["coverage"] == 0

    assert result["demand_units"] is None


def test_unknown_forecast(forecasts):

    forecasts.loc[
        0,
        "Point_Forecast",
    ] = np.nan

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2026-11-01",

        10,
    )

    assert result["demand_units"] is None


def test_known_zero_forecast(forecasts):

    forecasts.loc[
        0,
        "Point_Forecast",
    ] = 0

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2026-11-01",

        10,
    )

    assert result["demand_units"] == 0

    assert result["complete"]


def test_zero_day_horizon(forecasts):

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2026-11-01",

        0,
    )

    assert result["demand_units"] == 0

    assert result["coverage"] == 1


def test_duplicate_keys(forecasts):

    duplicate = pd.concat(

        [forecasts, forecasts],

        ignore_index=True,
    )

    with pytest.raises(ValueError):

        LeadTimeDemand(duplicate)


def test_negative_forecast(forecasts):

    forecasts.loc[
        0,
        "Point_Forecast",
    ] = -1

    with pytest.raises(ValueError):

        LeadTimeDemand(forecasts)


def test_infinite_forecast(forecasts):

    forecasts.loc[
        0,
        "Point_Forecast",
    ] = np.inf

    with pytest.raises(ValueError):

        LeadTimeDemand(forecasts)


def test_noncanonical_month(forecasts):

    forecasts.loc[
        0,
        "Target_Date",
    ] = pd.Timestamp(
        "2026-11-15"
    )

    with pytest.raises(ValueError):

        LeadTimeDemand(forecasts)


def test_leap_year():

    forecasts = pd.DataFrame({

        "Target_Date": [

            "2028-02-01",

            "2028-03-01",
        ],

        "SKU_ID": "A",

        "Region": "India",

        "Point_Forecast": [

            2900,

            6200,
        ],
    })

    result = LeadTimeDemand(
        forecasts
    ).estimate(

        "A", "India",

        "2028-02-28",

        4,
    )

    assert result["demand_units"] == 600


def test_source_immutable(forecasts):

    original = forecasts.copy(
        deep=True
    )

    LeadTimeDemand(forecasts).estimate(

        "A", "India",

        "2026-11-21",

        20,
    )

    pd.testing.assert_frame_equal(

        forecasts,

        original,
    )
