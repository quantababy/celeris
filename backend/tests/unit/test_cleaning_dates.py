
import pandas as pd
import pytest

from app.pipeline.cleaning.dates import (
    DateNormalizer,
)
from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("2026-01", "2026-01-01"),
        ("2026/01", "2026-01-01"),
        ("Jan-26", "2026-01-01"),
        ("01/2026", "2026-01-01"),
        ("2026-01-25", "2026-01-01"),
        ("25/01/2026", "2026-01-01"),
    ],
)
def test_supported_dates(raw, expected):

    parsed = DateNormalizer().parse(raw)

    assert parsed.status == "valid"

    assert (
        parsed.value.strftime("%Y-%m-%d")
        == expected
    )


def test_ambiguous_date():

    parsed = DateNormalizer().parse(
        "01/02/2026"
    )

    assert parsed.status == "ambiguous"
    assert parsed.value is None


def test_invalid_date():

    parsed = DateNormalizer().parse(
        "2026-15-01"
    )

    assert parsed.status == "invalid"


def test_date_authoritative():

    df = pd.DataFrame({
        "Date": ["2026-01"],
        "Year": ["2025"],
        "Month": ["12"],
    })

    ledger = IssueLedger()

    result = DateNormalizer().normalize(
        df,
        ledger,
        "train.csv",
    )

    assert result.iloc[0]["Year"] == 2026
    assert result.iloc[0]["Month"] == 1

    assert len(ledger) == 3

    assert df.iloc[0]["Year"] == "2025"


def test_unresolved_dates_preserved():

    df = pd.DataFrame({
        "Date": ["01/02/2026"]
    })

    result = DateNormalizer().normalize(
        df,
        IssueLedger(),
        "train.csv",
    )

    assert (
        result.iloc[0]["Date"]
        == "01/02/2026"
    )

    assert (
        result.iloc[0]["_date_status"]
        == "ambiguous"
    )
