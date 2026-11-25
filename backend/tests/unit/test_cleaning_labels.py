
import pandas as pd
import pytest

from app.pipeline.cleaning.labels import (
    LabelNormalizer,
)
from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


def test_whitespace_normalization():

    df = pd.DataFrame({
        "Region": [" India ", "North   America"]
    })

    normalizer = LabelNormalizer({
        "Region": {}
    })

    result = normalizer.normalize(
        df,
        IssueLedger(),
        "train.csv",
    )

    assert result["Region"].tolist() == [
        "India",
        "North America",
    ]


def test_reviewed_alias_mapping():

    df = pd.DataFrame({
        "Region": ["IND", " india "]
    })

    normalizer = LabelNormalizer({
        "Region": {
            "IND": "India",
        }
    })

    ledger = IssueLedger()

    result = normalizer.normalize(
        df,
        ledger,
        "train.csv",
    )

    assert result["Region"].tolist() == [
        "India",
        "India",
    ]

    assert len(ledger) == 2


def test_sku_identifiers_preserved():

    df = pd.DataFrame({
        "SKU_ID": ["0001", "abc", "ABC"]
    })

    result = LabelNormalizer({
        "SKU_ID": {}
    }).normalize(
        df,
        IssueLedger(),
        "train.csv",
    )

    assert result["SKU_ID"].tolist() == [
        "0001", "abc", "ABC"
    ]


def test_conflicting_aliases():

    with pytest.raises(ValueError):

        LabelNormalizer.build_lookup({
            "IND": "India",
            "ind": "Indonesia",
        })
