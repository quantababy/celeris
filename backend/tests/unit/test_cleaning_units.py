
from decimal import Decimal

import pandas as pd
import pytest

from app.pipeline.cleaning.units import (
    NumericNormalizer,
)
from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("100", "100"),
        ("1,000", "1000"),
        ("2,500.75", "2500.75"),
        ("1e3", "1000"),
        ("(500)", "-500"),
        ("-300", "-300"),
    ],
)
def test_valid_numeric_values(raw, expected):

    result = NumericNormalizer().parse(raw)

    assert result.status == "valid"

    assert result.value == Decimal(expected)


@pytest.mark.parametrize(
    "raw",
    [
        "12,34",
        "abc",
        "10 USD",
        "1,2,3",
    ],
)
def test_invalid_numeric_values(raw):

    result = NumericNormalizer().parse(raw)

    assert result.value is None
    assert result.status == "invalid_numeric"


def test_missing_numeric_value():

    result = NumericNormalizer().parse(
        "NULL"
    )

    assert result.status == "missing"
    assert result.value is None


def test_negative_values_preserved():

    df = pd.DataFrame({
        "Units_Sold": ["-300"]
    })

    ledger = IssueLedger()

    result = NumericNormalizer().normalize_column(
        df,
        ledger,
        "train.csv",
        "Units_Sold",
        integer_expected=True,
        non_negative_expected=True,
    )

    assert (
        result.iloc[0]["Units_Sold_numeric"]
        == -300
    )

    assert (
        result.iloc[0]["_Units_Sold_status"]
        == "negative_value"
    )


def test_fractional_units_flagged():

    df = pd.DataFrame({
        "Units_Sold": ["1.5"]
    })

    result = NumericNormalizer().normalize_column(
        df,
        IssueLedger(),
        "train.csv",
        "Units_Sold",
        integer_expected=True,
    )

    assert (
        result.iloc[0]["_Units_Sold_status"]
        == "fractional_units"
    )


def test_original_numeric_values_preserved():

    df = pd.DataFrame({
        "Units_Sold": ["1,000"]
    })

    result = NumericNormalizer().normalize_column(
        df,
        IssueLedger(),
        "train.csv",
        "Units_Sold",
    )

    assert result.iloc[0]["Units_Sold"] == "1,000"

    assert (
        result.iloc[0]["Units_Sold_numeric"]
        == 1000
    )
