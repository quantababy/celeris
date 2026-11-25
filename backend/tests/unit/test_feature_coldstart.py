
import pandas as pd

from app.pipeline.features.coldstart import (
    ColdStartFeatures,
)


def fixture():

    return pd.DataFrame({
        "Origin": pd.to_datetime(
            ["2026-10-01"] * 2
        ),

        "SKU_ID": ["OLD", "NEW"],
        "Region": ["India", "India"],

        "Predecessor_SKU": [
            None, "OLD"
        ],

        "lag_1": [100, None],

        "lag_12": [80, None],

        "rolling_6_mean": [90, None],

        "rolling_12_mean": [85, None],

        "rolling_12_count": [12, 0],

        "intermittency_adi": [1, None],

        "intermittency_cv2": [0.1, None],
    })


def test_predecessor_lookup():

    result = ColdStartFeatures().transform(
        fixture()
    )

    row = result[
        result["SKU_ID"].eq("NEW")
    ].iloc[0]

    assert row["predecessor_lag_1"] == 100

    assert row[
        "predecessor_history_available"
    ] == 1


def test_cold_start_detection():

    result = ColdStartFeatures().transform(
        fixture()
    )

    row = result[
        result["SKU_ID"].eq("NEW")
    ].iloc[0]

    assert row[
        "coldstart_insufficient_history"
    ] == 1


def test_predecessor_disabled():

    result = ColdStartFeatures(
        enable_predecessor_features=False
    ).transform(fixture())

    assert result[
        "predecessor_lag_1"
    ].isna().all()


def test_wrong_region_not_used():

    source = fixture()

    source.loc[0, "Region"] = "Europe"

    result = ColdStartFeatures().transform(
        source
    )

    assert result[
        "predecessor_lag_1"
    ].isna().all()


def test_self_reference_rejected():

    source = fixture()

    source.loc[
        0, "Predecessor_SKU"
    ] = "OLD"

    result = ColdStartFeatures().transform(
        source
    )

    old = result[
        result["SKU_ID"].eq("OLD")
    ].iloc[0]

    assert pd.isna(
        old["predecessor_lag_1"]
    )
