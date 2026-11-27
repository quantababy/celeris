
import numpy as np
import pandas as pd
import pytest

from app.pipeline.product_intelligence.forecast_exposure import (
    LifecycleForecastExposure,
)


def forecasts():

    return pd.DataFrame({

        "Origin":
            pd.Timestamp("2026-10-01"),

        "Target_Date":
            pd.date_range(
                "2026-11-01",
                periods=6,
                freq="MS",
            ),

        "SKU_ID": "OLD",

        "Region": "India",

        "Horizon":
            list(range(1, 7)),

        "Point_Forecast":
            [100., 80., 60., 40., 20., 10.],
    })


def lifecycle(
    verified=True,
    launch="2020-01-01",
    eol="2027-01-01",
):

    return pd.DataFrame({

        "SKU_ID": ["OLD"],

        "lifecycle_stage": [
            "approaching_eol"
        ],

        "master_metadata_verified": [
            verified
        ],

        "launch_date": [launch],

        "eol_date": [eol],
    })


def test_forecast_exposure_totals():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(),
    )["items"].iloc[0]

    assert result[
        "complete_forecast_units"
    ] == 310

    assert result[
        "near_term_forecast_units"
    ] == 240


def test_eol_month_included():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(),
    )["items"].iloc[0]

    assert result[
        "through_eol_forecast_units"
    ] == 240

    assert result[
        "post_eol_forecast_units"
    ] == 70


def test_post_eol_share():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(),
    )["items"].iloc[0]

    assert result[
        "post_eol_share_pct"
    ] == pytest.approx(
        70 / 310 * 100
    )


def test_post_eol_review():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(),
    )["items"].iloc[0]

    assert "positive_post_eol_forecast" in (
        result["review_signals"]
    )

    assert result["review_required"]

    assert not result[
        "automatic_forecast_change"
    ]


def test_unverified_master():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(verified=False),
    )["items"].iloc[0]

    assert pd.isna(
        result["post_eol_forecast_units"]
    )

    assert "unverified_lifecycle" in (
        result["review_signals"]
    )


def test_missing_eol():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(eol=None),
    )["items"].iloc[0]

    assert pd.isna(
        result["post_eol_forecast_units"]
    )


def test_missing_forecast():

    frame = forecasts()

    frame.loc[
        4,
        "Point_Forecast",
    ] = np.nan

    result = LifecycleForecastExposure().run(

        frame,

        lifecycle(),
    )["items"].iloc[0]

    assert result[
        "forecast_coverage"
    ] == pytest.approx(5 / 6)

    assert pd.isna(
        result["complete_forecast_units"]
    )

    assert pd.isna(
        result["post_eol_forecast_units"]
    )

    assert result[
        "post_eol_known_units"
    ] == 50

    assert "positive_post_eol_forecast" in (
        result["review_signals"]
    )


def test_no_post_eol_window():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(eol="2030-01-01"),
    )["items"].iloc[0]

    assert result[
        "post_eol_forecast_units"
    ] == 0


def test_prelaunch_exposure():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(
            launch="2027-01-01"
        ),
    )["items"].iloc[0]

    assert result[
        "prelaunch_forecast_units"
    ] == 180

    assert "positive_prelaunch_forecast" in (
        result["review_signals"]
    )


def test_wrong_origin():

    with pytest.raises(
        ValueError,
        match="origins differ",
    ):

        LifecycleForecastExposure().run(

            forecasts(),

            lifecycle(),

            expected_origin="2026-09-01",
        )


def test_duplicate_forecast():

    frame = forecasts()

    with pytest.raises(ValueError):

        LifecycleForecastExposure().run(

            pd.concat([frame, frame]),

            lifecycle(),
        )


@pytest.mark.parametrize(
    "value",
    [-1.0, float("inf")],
)
def test_invalid_forecast(value):

    frame = forecasts()

    frame.loc[
        0,
        "Point_Forecast",
    ] = value

    with pytest.raises(ValueError):

        LifecycleForecastExposure().run(

            frame,

            lifecycle(),
        )


def test_string_false():

    result = LifecycleForecastExposure().run(

        forecasts(),

        lifecycle(verified="False"),
    )["items"].iloc[0]

    assert not result[
        "master_metadata_verified"
    ]


def test_forecast_inputs_immutable():

    frame = forecasts()

    original = frame.copy(deep=True)

    reference = lifecycle()

    original_reference = reference.copy(
        deep=True
    )

    LifecycleForecastExposure().run(

        frame,

        reference,
    )

    pd.testing.assert_frame_equal(

        frame,

        original,
    )

    pd.testing.assert_frame_equal(

        reference,

        original_reference,
    )
