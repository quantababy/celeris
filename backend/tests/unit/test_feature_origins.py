
import pandas as pd
import pytest

from app.pipeline.features.origins import (
    OriginBuilder,
)


def snapshots():

    return pd.DataFrame({
        "Origin": pd.to_datetime(
            ["2026-10-01"]
        ),

        "SKU_ID": ["A"],
        "Region": ["India"],

        "lag_1": [100],

        "rolling_12_count": [12],

        "history_cutoff": pd.to_datetime(
            ["2026-10-01"]
        ),

        "_launch": pd.to_datetime(
            ["2020-01-01"]
        ),

        "_eol": pd.to_datetime(
            ["2028-12-01"]
        ),
    })


def forecast_keys():

    return pd.DataFrame({
        "Date": pd.date_range(
            "2026-11-01",
            periods=19,
            freq="MS",
        ),

        "SKU_ID": ["A"] * 19,

        "Region": ["India"] * 19,
    })


def test_nineteen_horizons():

    result = OriginBuilder().expand(
        snapshots()
    )

    assert len(result) == 19

    assert result["Horizon"].tolist() == (
        list(range(1, 20))
    )


def test_final_forecast_month():

    result = OriginBuilder().expand(
        snapshots()
    )

    assert result.iloc[-1][
        "Target_Date"
    ] == pd.Timestamp("2028-05-01")


def test_fixed_historical_features():

    result = OriginBuilder().expand(
        snapshots()
    )

    assert result["lag_1"].eq(100).all()


def test_exact_inference_keys():

    keys = forecast_keys().iloc[[5, 0, 18]]

    result = OriginBuilder().inference(
        snapshots(),
        keys,
        "2026-10-01",
    )

    assert len(result) == 3

    assert result["Horizon"].tolist() == [
        6, 1, 19
    ]


def test_outside_forecast_window():

    keys = forecast_keys()

    keys.loc[0, "Date"] = pd.Timestamp(
        "2028-06-01"
    )

    with pytest.raises(ValueError):

        OriginBuilder().inference(
            snapshots(),
            keys,
            "2026-10-01",
        )


def test_expansion_size_limit():

    with pytest.raises(ValueError):

        OriginBuilder(
            maximum_output_rows=10
        ).expand(snapshots())


def test_training_cutoff():

    targets = pd.DataFrame({
        "Date": pd.to_datetime([
            "2026-11-01",
            "2026-12-01",
        ]),

        "SKU_ID": ["A", "A"],
        "Region": ["India", "India"],

        "history_demand": [120, 130],
    })

    result = OriginBuilder().training(
        snapshots(),
        targets,
        as_of="2026-11-01",
    )

    assert len(result) == 1

    assert result.iloc[0]["Target"] == 120


def test_delayed_label_availability():

    targets = pd.DataFrame({
        "Date": pd.to_datetime([
            "2026-11-01",
            "2026-12-01",
        ]),

        "SKU_ID": ["A", "A"],
        "Region": ["India", "India"],

        "history_demand": [120, 130],
    })

    result = OriginBuilder().training(
        snapshots(),
        targets,
        as_of="2026-12-01",
        label_delay_months=1,
    )

    assert len(result) == 1

    assert result.iloc[0]["Target"] == 120
