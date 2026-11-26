
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.submission import (
    SubmissionBuilder,
    SUBMISSION_COLUMNS,
)


def keys():

    return pd.DataFrame({

        "Date": [
            "2026-11-01",
            "2026-12-01",
        ],

        "SKU_ID": [
            "0001", "0001"
        ],

        "Region": [
            "India", "India"
        ],
    })


def forecasts():

    result = keys().rename(
        columns={
            "Date": "Target_Date"
        }
    )

    result["Point_Forecast"] = [
        100.5, 200.4
    ]

    return result


def test_submission_columns():

    result = SubmissionBuilder().build(
        keys(),
        forecasts(),
    )

    assert list(
        result.columns
    ) == SUBMISSION_COLUMNS


def test_half_up_rounding():

    result = SubmissionBuilder().build(
        keys(),
        forecasts(),
    )

    assert result[
        "Units_Sold_Forecast"
    ].tolist() == [
        101, 200
    ]


def test_leading_zero_preserved():

    result = SubmissionBuilder().build(
        keys(),
        forecasts(),
    )

    assert result["SKU_ID"].eq(
        "0001"
    ).all()


def test_original_order_preserved():

    result = SubmissionBuilder().build(
        keys(),

        forecasts().iloc[::-1],
    )

    assert result[
        "Date"
    ].tolist() == keys()[
        "Date"
    ].tolist()


def test_missing_prediction_rejected():

    source = forecasts()

    source.loc[
        0,
        "Point_Forecast",
    ] = np.nan

    with pytest.raises(ValueError):

        SubmissionBuilder().build(
            keys(),
            source,
        )


def test_negative_prediction_rejected():

    source = forecasts()

    source.loc[
        0,
        "Point_Forecast",
    ] = -10

    with pytest.raises(ValueError):

        SubmissionBuilder().build(
            keys(),
            source,
        )


def test_duplicate_keys_rejected():

    source = pd.concat(
        [
            forecasts(),
            forecasts().iloc[:1],
        ],

        ignore_index=True,
    )

    with pytest.raises(ValueError):

        SubmissionBuilder().build(
            keys(),
            source,
        )


def test_wrong_forecast_keys_rejected():

    source = forecasts()

    source.loc[
        0,
        "Region",
    ] = "Europe"

    with pytest.raises(ValueError):

        SubmissionBuilder().build(
            keys(),
            source,
        )


def test_expected_row_count():

    with pytest.raises(ValueError):

        SubmissionBuilder(
            expected_rows=58219,
        ).build(
            keys(),
            forecasts(),
        )


def test_submission_roundtrip(tmp_path):

    builder = SubmissionBuilder()

    result = builder.build(
        keys(),
        forecasts(),
    )

    path = builder.write(
        result,

        keys(),

        tmp_path / "submission.csv",
    )

    restored = pd.read_csv(
        path,

        dtype={
            "SKU_ID": "string"
        },
    )

    assert restored[
        "SKU_ID"
    ].eq("0001").all()

    assert restored[
        "Units_Sold_Forecast"
    ].tolist() == [101, 200]
