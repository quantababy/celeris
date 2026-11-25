
import pandas as pd

from app.pipeline.cleaning.ledger import IssueLedger

from app.pipeline.cleaning.lifecycle import (
    LifecycleValidator,
)


def make_master():

    return pd.DataFrame({
        "SKU_ID": ["A"],
        "Launch_Date": ["2020-01"],
        "EOL_Date": ["2026-03"],
    })


def make_sales(dates, sku="A"):

    return pd.DataFrame({
        "SKU_ID": [sku] * len(dates),

        "_parsed_date": pd.to_datetime(
            dates
        ),

        "Units_Observed": [100] * len(dates),
    })


def test_active_product():

    result = LifecycleValidator().inspect(
        make_sales(["2026-01-01"]),
        make_master(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["_lifecycle_status"] == (
        "active"
    )


def test_eol_month_included():

    result = LifecycleValidator().inspect(
        make_sales(["2026-03-01"]),
        make_master(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["_lifecycle_status"] == (
        "active"
    )


def test_prelaunch_flagged():

    result = LifecycleValidator().inspect(
        make_sales(["2019-12-01"]),
        make_master(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["_lifecycle_status"] == (
        "pre_launch_review"
    )


def test_post_eol_flagged():

    result = LifecycleValidator().inspect(
        make_sales(["2026-04-01"]),
        make_master(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["_lifecycle_status"] == (
        "post_eol_review"
    )


def test_persistent_post_eol_sales():

    df = make_sales([
        "2026-04-01",
        "2026-05-01",
        "2026-06-01",
    ])

    result = LifecycleValidator().inspect(
        df,
        make_master(),
        IssueLedger(),
        "train.csv",
    )

    assert (
        result["_lifecycle_status"]
        == "possible_master_eol_error"
    ).all()

    assert len(result) == 3


def test_unknown_sku():

    result = LifecycleValidator().inspect(
        make_sales(["2026-01-01"], sku="B"),
        make_master(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["_lifecycle_status"] == (
        "missing_master"
    )


def test_invalid_master_range():

    master = pd.DataFrame({
        "SKU_ID": ["A"],
        "Launch_Date": ["2026-01"],
        "EOL_Date": ["2025-01"],
    })

    refs = LifecycleValidator().build_master(
        master
    )

    assert refs["A"]["valid"] is False
