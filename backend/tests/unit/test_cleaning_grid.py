
import pandas as pd
import pytest

from app.pipeline.cleaning.ledger import IssueLedger

from app.pipeline.cleaning.grid import (
    DemandGridBuilder,
)


def make_sales(dates, units=None):

    return pd.DataFrame({
        "Date": pd.to_datetime(dates),
        "SKU_ID": ["A"] * len(dates),
        "Region": ["India"] * len(dates),
        "Units_Observed": (
            units or [100] * len(dates)
        ),
    })


def make_pairs():

    return pd.DataFrame({
        "SKU_ID": ["A"],
        "Region": ["India"],
    })


def make_master():

    return {
        "A": {
            "launch": pd.Timestamp("2020-01-01"),
            "eol": pd.Timestamp("2026-12-01"),
            "valid": True,
        }
    }


def test_quarterly_cycle():

    dates = pd.date_range(
        "2024-01-01",
        periods=8,
        freq="3MS",
    )

    cycle = DemandGridBuilder().estimate_cycle(
        dates
    )

    assert cycle.cycle == 3

    assert cycle.support == 1.0


def test_insufficient_history():

    cycle = DemandGridBuilder().estimate_cycle(
        ["2026-01-01", "2026-04-01"]
    )

    assert cycle.cycle is None


def test_missing_month_not_assumed_zero():

    grid = DemandGridBuilder().build(
        make_sales(["2026-01-01"]),
        make_pairs(),
        make_master(),
        IssueLedger(),
        history_start="2026-01-01",
        history_end="2026-03-01",
    )

    assert grid["row_status"].tolist() == [
        "observed",
        "unknown",
        "unknown",
    ]

    assert pd.isna(
        grid.iloc[1]["Units_Observed"]
    )


def test_recorded_zero_preserved():

    grid = DemandGridBuilder().build(
        make_sales(
            ["2026-01-01"],
            units=[0],
        ),
        make_pairs(),
        make_master(),
        IssueLedger(),
        history_start="2026-01-01",
        history_end="2026-01-01",
    )

    assert grid.iloc[0]["row_status"] == "observed"

    assert grid.iloc[0]["Units_Observed"] == 0


def test_prelaunch_structural():

    grid = DemandGridBuilder().build(
        make_sales(["2020-01-01"]),
        make_pairs(),
        make_master(),
        IssueLedger(),
        history_start="2019-12-01",
        history_end="2020-01-01",
    )

    assert grid.iloc[0]["row_status"] == "structural"

    assert pd.isna(
        grid.iloc[0]["Units_Observed"]
    )


def test_off_cycle_zeros():

    dates = pd.date_range(
        "2024-01-01",
        periods=8,
        freq="3MS",
    )

    grid = DemandGridBuilder().build(
        make_sales(dates),
        make_pairs(),
        make_master(),
        IssueLedger(),
        history_start="2024-01-01",
        history_end="2025-12-01",
    )

    assert (
        grid["row_status"] == "observed"
    ).sum() == 8

    assert (
        grid["row_status"] == "true_zero"
    ).sum() == 16


def test_duplicate_business_keys_rejected():

    df = make_sales([
        "2026-01-01",
        "2026-01-01",
    ])

    with pytest.raises(
        ValueError,
        match="duplicate business keys",
    ):

        DemandGridBuilder().build(
            df,
            make_pairs(),
            make_master(),
            IssueLedger(),
        )


def test_grid_size_limit():

    with pytest.raises(
        ValueError,
        match="row limit",
    ):

        DemandGridBuilder(
            max_grid_rows=1
        ).build(
            make_sales(["2026-01-01"]),
            make_pairs(),
            make_master(),
            IssueLedger(),
            history_start="2026-01-01",
            history_end="2026-03-01",
        )
