
import pandas as pd
import pytest

from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


def test_ledger_records_changes():

    ledger = IssueLedger()

    entry = ledger.log(
        rule_id="R01",
        filename="train.csv",
        row_reference=10,
        column="Date",
        before="Jan-26",
        after="2026-01-01",
        action="corrected",
    )

    assert len(ledger) == 1
    assert entry.rule_id == "R01"
    assert entry.before == "Jan-26"
    assert entry.after == "2026-01-01"


def test_ledger_summary():

    ledger = IssueLedger()

    for rule in ("R01", "R02"):

        ledger.log(
            rule_id=rule,
            filename="train.csv",
            row_reference=5,
        )

    summary = ledger.summary()

    assert summary["total_issues"] == 2
    assert summary["unique_rows_affected"] == 1
    assert summary["by_rule"]["R01"] == 1


def test_invalid_confidence():

    ledger = IssueLedger()

    with pytest.raises(ValueError):

        ledger.log(
            rule_id="R01",
            filename="train.csv",
            row_reference=1,
            confidence=1.5,
        )


def test_ledger_parquet_export(tmp_path):

    ledger = IssueLedger()

    ledger.log(
        rule_id="R01",
        filename="train.csv",
        row_reference=1,
        before="old",
        after="new",
        action="corrected",
    )

    path = tmp_path / "ledger.parquet"

    ledger.save(path)

    result = pd.read_parquet(path)

    assert len(result) == 1
    assert result.iloc[0]["after"] == "new"
