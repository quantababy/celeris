
import pandas as pd

from app.pipeline.cleaning.dedup import (
    DuplicateResolver,
)
from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


def test_latest_record_retained():

    df = pd.DataFrame({
        "Record_ID": ["R001", "R001"],
        "Load_Timestamp": [
            "2026-01-01T09:00:00",
            "2026-01-02T09:00:00",
        ],
        "Units_Sold": ["100", "120"],
    })

    ledger = IssueLedger()

    result = DuplicateResolver().resolve_record_ids(
        df,
        ledger,
        "train.csv",
    )

    assert len(result) == 1
    assert result.iloc[0]["Units_Sold"] == "120"

    assert len(ledger) == 1
    assert ledger.entries[0].action == "removed"


def test_identical_duplicate_removed():

    df = pd.DataFrame({
        "Record_ID": ["A", "A"],
        "Units_Sold": ["10", "10"],
    })

    result = DuplicateResolver().resolve_record_ids(
        df,
        IssueLedger(),
        "train.csv",
    )

    assert len(result) == 1


def test_conflicting_timestamp_preserved():

    df = pd.DataFrame({
        "Record_ID": ["A", "A"],
        "Load_Timestamp": [
            "2026-01-01",
            "2026-01-01",
        ],
        "Units_Sold": ["10", "20"],
    })

    result = DuplicateResolver().resolve_record_ids(
        df,
        IssueLedger(),
        "train.csv",
    )

    assert len(result) == 2

    assert (
        result["_record_duplicate_status"]
        == "unresolved"
    ).all()


def test_customer_splits_preserved():

    df = pd.DataFrame({
        "Date": [
            "2026-01-01",
            "2026-01-01",
        ],
        "SKU_ID": ["A", "A"],
        "Region": ["India", "India"],
        "Customer_Name": ["X", "Y"],
        "Units_Sold": ["10", "20"],
    })

    result = DuplicateResolver().inspect_business_keys(
        df,
        IssueLedger(),
        "train.csv",
    )

    assert len(result) == 2

    assert (
        result["_business_key_status"]
        == "possible_customer_split"
    ).all()
