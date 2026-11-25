
import pandas as pd
import pytest

from app.pipeline.cleaning.ledger import IssueLedger

from app.pipeline.cleaning.prices import (
    PriceReference,
    PriceReconciler,
)


def make_sales(prices, units=None, revenues=None):

    n = len(prices)

    units = units or [100] * n

    if revenues is None:

        revenues = [
            u * p
            for u, p in zip(units, prices)
        ]

    return pd.DataFrame({
        "SKU_ID": ["A"] * n,

        "_parsed_date": pd.to_datetime(
            ["2026-01-01"] * n
        ),

        "Units_Sold_numeric": units,

        "Unit_Price_numeric": prices,

        "Revenue_numeric": revenues,
    })


def references():

    return {
        ("A", 2026): PriceReference(
            "A", 2026, 50.0, 10, 1.0
        )
    }


def test_reference_dominant_price():

    df = make_sales(
        [50] * 9 + [5000]
    )

    result = PriceReconciler().build_reference(
        df
    )

    assert result[("A", 2026)].price == 50

    assert result[("A", 2026)].support == pytest.approx(
        0.9
    )


def test_reference_insufficient_data():

    df = make_sales([50, 50])

    assert not PriceReconciler().build_reference(
        df
    )


def test_reference_weak_support():

    df = make_sales(
        [50, 50, 50, 60, 60]
    )

    assert not PriceReconciler().build_reference(
        df
    )


def test_valid_transaction():

    result = PriceReconciler().reconcile(
        make_sales([50]),
        references(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["_price_status"] == (
        "reference_matched"
    )

    assert result.iloc[0]["_revenue_status"] == (
        "reconciled"
    )


def test_supported_scale_repair():

    df = make_sales(
        [5000],
        revenues=[5000],
    )

    ledger = IssueLedger()

    result = PriceReconciler(
        auto_repair=True
    ).reconcile(
        df,
        references(),
        ledger,
        "train.csv",
    )

    assert result.iloc[0]["Price_USD"] == 50

    assert result.iloc[0]["Revenue_USD"] == 5000

    assert result.iloc[0]["_price_status"] == (
        "scale_corrected"
    )

    assert len(ledger) == 1


def test_auto_repair_disabled():

    df = make_sales(
        [5000],
        revenues=[5000],
    )

    result = PriceReconciler().reconcile(
        df,
        references(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["Price_USD"] == 5000


def test_ambiguous_scale_error_preserved():

    df = make_sales([5000])

    result = PriceReconciler(
        auto_repair=True
    ).reconcile(
        df,
        references(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["Price_USD"] == 5000

    assert result.iloc[0]["_price_status"] == (
        "suspected_scale_error"
    )


def test_large_order_preserved():

    df = make_sales(
        [50],
        units=[100000],
    )

    result = PriceReconciler().reconcile(
        df,
        references(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["Units_Observed"] == 100000

    assert result.iloc[0]["_revenue_status"] == (
        "reconciled"
    )


def test_missing_reference():

    result = PriceReconciler().reconcile(
        make_sales([50]),
        {},
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["_price_status"] == (
        "reference_unavailable"
    )


def test_event_price_preserved():

    df = make_sales([5000], revenues=[5000])

    df["price_event"] = True

    result = PriceReconciler(
        auto_repair=True
    ).reconcile(
        df,
        references(),
        IssueLedger(),
        "train.csv",
        event_column="price_event",
    )

    assert result.iloc[0]["Price_USD"] == 5000

    assert result.iloc[0]["_price_status"] == (
        "event_review"
    )


def test_revenue_mismatch_flagged():

    result = PriceReconciler().reconcile(
        make_sales([50], revenues=[7000]),
        references(),
        IssueLedger(),
        "train.csv",
    )

    assert result.iloc[0]["_revenue_status"] == (
        "mismatch"
    )

    assert result.iloc[0]["Revenue_USD"] == 7000
