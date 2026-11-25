
import pandas as pd
import pytest

from app.pipeline.cleaning.aggregation import (
    SalesAggregator,
)

from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


def transactions():

    return pd.DataFrame({
        "Date": [
            "2026-01-01",
            "2026-01-01",
        ],
        "SKU_ID": ["A", "A"],
        "Region": ["India", "India"],
        "Record_ID": ["R1", "R2"],
        "Customer_Name": ["X", "Y"],

        "Units_Observed": [100, 200],
        "Revenue_USD": [5000, 12000],
        "Price_USD": [50, 60],

        "_date_status": ["valid"] * 2,
        "_record_duplicate_status": ["unique"] * 2,
        "_Units_Sold_status": ["valid"] * 2,
        "_lifecycle_status": ["active"] * 2,

        "_revenue_status": ["reconciled"] * 2,
        "_price_status": ["reference_matched"] * 2,
    })


def test_approved_customer_split_aggregation():

    ledger = IssueLedger()

    aggregator = SalesAggregator(
        allow_customer_splits=True
    )

    eligible, unresolved = aggregator.prepare(
        transactions(),
        ledger,
    )

    result = aggregator.aggregate(
        eligible,
        ledger,
    )

    assert len(unresolved) == 0

    assert len(result) == 1

    assert result.iloc[0]["Units_Observed"] == 300

    assert result.iloc[0]["Revenue_USD"] == 17000

    assert result.iloc[0]["Price_USD"] == pytest.approx(
        17000 / 300
    )

    assert result.iloc[0]["transaction_count"] == 2


def test_unapproved_splits_quarantined():

    aggregator = SalesAggregator()

    eligible, unresolved = aggregator.prepare(
        transactions(),
        IssueLedger(),
    )

    assert eligible.empty

    assert len(unresolved) == 2


def test_partial_month_not_aggregated():

    df = transactions()

    df.loc[
        1, "_Units_Sold_status"
    ] = "negative_value"

    aggregator = SalesAggregator(
        allow_customer_splits=True
    )

    eligible, unresolved = aggregator.prepare(
        df,
        IssueLedger(),
    )

    assert eligible.empty

    assert len(unresolved) == 2


def test_financial_error_does_not_destroy_units():

    df = transactions()

    df.loc[
        1, "_revenue_status"
    ] = "mismatch"

    aggregator = SalesAggregator(
        allow_customer_splits=True
    )

    eligible, unresolved = aggregator.prepare(
        df,
        IssueLedger(),
    )

    result = aggregator.aggregate(
        eligible,
        IssueLedger(),
    )

    assert unresolved.empty

    assert result.iloc[0]["Units_Observed"] == 300

    assert pd.isna(
        result.iloc[0]["Revenue_USD"]
    )


def test_invalid_date_quarantined():

    df = transactions().iloc[:1].copy()

    df["_date_status"] = "ambiguous"

    eligible, unresolved = (
        SalesAggregator().prepare(
            df,
            IssueLedger(),
        )
    )

    assert eligible.empty

    assert len(unresolved) == 1


def test_unresolved_duplicate_quarantined():

    df = transactions().iloc[:1].copy()

    df["_record_duplicate_status"] = "unresolved"

    eligible, unresolved = (
        SalesAggregator().prepare(
            df,
            IssueLedger(),
        )
    )

    assert eligible.empty

    assert len(unresolved) == 1
