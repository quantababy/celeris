
import numpy as np
import pandas as pd
import pytest

from app.pipeline.features.calendar import (
    CalendarFeatures,
)


def fixture():

    return pd.DataFrame({
        "Date": pd.date_range(
            "2024-01-01",
            periods=12,
            freq="MS",
        )
    })


def test_month_encoding():

    result = CalendarFeatures().transform(
        fixture()
    )

    assert result["calendar_month"].tolist() == (
        list(range(1, 13))
    )


def test_cyclical_unit_circle():

    result = CalendarFeatures().transform(
        fixture()
    )

    magnitude = (
        result["calendar_month_sin"] ** 2
        + result["calendar_month_cos"] ** 2
    )

    assert np.allclose(
        magnitude,
        1.0,
    )


def test_leap_year():

    result = CalendarFeatures().transform(
        fixture()
    )

    assert result.iloc[1][
        "calendar_days_in_month"
    ] == 29


def test_quarter_end():

    result = CalendarFeatures().transform(
        fixture()
    )

    assert result[
        "calendar_is_quarter_end"
    ].sum() == 4


def test_custom_prefix():

    result = CalendarFeatures().transform(
        fixture(),
        prefix="target_",
    )

    assert "target_month" in result

    assert "calendar_month" not in result


def test_missing_date_rejected():

    df = pd.DataFrame({
        "Date": [None]
    })

    with pytest.raises(ValueError):

        CalendarFeatures().transform(df)
