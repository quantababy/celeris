
import pandas as pd
import pytest

from app.pipeline.anomalies.stockouts import (
    StockoutEngine,
)


def stockouts():

    return pd.DataFrame({
        "Date": ["2026-01-01"],

        "SKU_ID": ["A"],
        "Region": ["India"],

        "Shipped_Units": [100],
        "Backordered_Units": [40],
        "Lost_Sales": [30],
        "Carried_In_Backlog": [10],
    })


def test_requested_demand():

    result = StockoutEngine().analyze(
        stockouts()
    )

    row = result.iloc[0]

    assert row["requested_demand"] == 160

    assert row["net_demand_adjustment"] == 60

    assert row["stockout_detected"]


def test_carried_in_backlog():

    df = stockouts()

    df["Shipped_Units"] = 200
    df["Backordered_Units"] = 0
    df["Lost_Sales"] = 0
    df["Carried_In_Backlog"] = 80

    result = StockoutEngine().analyze(df)

    assert result.iloc[0][
        "requested_demand"
    ] == 120

    assert result.iloc[0][
        "net_demand_adjustment"
    ] == -80


def test_negative_input_rejected():

    df = stockouts()

    df["Lost_Sales"] = -20

    result = StockoutEngine().analyze(df)

    assert result.iloc[0][
        "stockout_accounting_status"
    ] == "invalid"


def test_fractional_units_rejected():

    df = stockouts()

    df["Shipped_Units"] = 100.5

    result = StockoutEngine().analyze(df)

    assert pd.isna(
        result.iloc[0]["requested_demand"]
    )


def test_negative_requested_demand():

    df = stockouts()

    df["Carried_In_Backlog"] = 500

    result = StockoutEngine().analyze(df)

    assert result.iloc[0][
        "stockout_accounting_status"
    ] == "invalid"


def test_reported_demand_reconciliation():

    df = stockouts()

    df["Requested_Units"] = 160

    result = StockoutEngine().analyze(df)

    assert result.iloc[0][
        "stockout_accounting_status"
    ] == "valid"


def test_reported_demand_mismatch():

    df = stockouts()

    df["Requested_Units"] = 999

    result = StockoutEngine().analyze(df)

    assert result.iloc[0][
        "stockout_accounting_status"
    ] == "invalid"


def test_duplicate_keys_rejected():

    df = pd.concat(
        [stockouts(), stockouts()],
        ignore_index=True,
    )

    with pytest.raises(
        ValueError,
        match="Duplicate stockout keys",
    ):

        StockoutEngine().analyze(df)


def test_missing_accounting_field():

    df = stockouts()

    df["Lost_Sales"] = None

    result = StockoutEngine().analyze(df)

    assert pd.isna(
        result.iloc[0]["requested_demand"]
    )


def test_conflicting_explicit_flag():

    df = stockouts()

    df["Stockout_Flag"] = False

    result = StockoutEngine().analyze(df)

    assert result.iloc[0][
        "stockout_accounting_status"
    ] == "invalid"
