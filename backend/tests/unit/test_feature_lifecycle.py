
import pandas as pd
import pytest

from app.pipeline.features.lifecycle import (
    LifecycleFeatures,
)


def master():

    return pd.DataFrame({
        "SKU_ID": ["A"],
        "Launch_Date": ["2020-01-01"],
        "EOL_Date": ["2026-12-01"],
        "Product_Family": ["Brakes"],
        "Predecessor_SKU": ["OLD_A"],
    })


def snapshots(origin="2026-10-01"):

    return pd.DataFrame({
        "SKU_ID": ["A"],
        "Region": ["India"],
        "Origin": pd.to_datetime([origin]),
    })


def engine():

    return LifecycleFeatures(
        master_availability_confirmed=True
    )


def test_product_age():

    result = engine().transform(
        snapshots(),
        master(),
    )

    assert result.iloc[0][
        "lifecycle_age_months"
    ] == 81


def test_eol_proximity():

    result = engine().transform(
        snapshots(),
        master(),
    )

    assert result.iloc[0][
        "lifecycle_months_to_eol"
    ] == 2

    assert result.iloc[0][
        "lifecycle_stage"
    ] == "approaching_eol"


def test_prelaunch():

    result = engine().transform(
        snapshots("2019-12-01"),
        master(),
    )

    assert result.iloc[0][
        "lifecycle_stage"
    ] == "prelaunch"


def test_cold_start():

    result = engine().transform(
        snapshots("2020-03-01"),
        master(),
    )

    assert result.iloc[0][
        "lifecycle_is_cold_start"
    ] == 1


def test_unverified_master_excluded():

    result = LifecycleFeatures().transform(
        snapshots(),
        master(),
    )

    assert pd.isna(
        result.iloc[0]["Product_Family"]
    )

    assert pd.isna(
        result.iloc[0]["lifecycle_age_months"]
    )


def test_invalid_master_dates():

    source = master()

    source["EOL_Date"] = "2019-01-01"

    with pytest.raises(ValueError):

        engine().prepare_master(
            source
        )


def test_duplicate_master_rejected():

    source = pd.concat(
        [master(), master()],
        ignore_index=True,
    )

    with pytest.raises(ValueError):

        engine().prepare_master(
            source
        )


def test_target_post_eol():

    result = engine().transform(
        snapshots(),
        master(),
    )

    result["Target_Date"] = pd.Timestamp(
        "2027-01-01"
    )

    result = LifecycleFeatures.target_features(
        result
    )

    assert result.iloc[0][
        "target_post_eol"
    ] == 1
