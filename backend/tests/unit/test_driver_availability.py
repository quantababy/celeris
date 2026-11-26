
import pandas as pd
import pytest

from app.pipeline.drivers.availability import (
    MacroVintageStore,
)


def fixture():

    return pd.DataFrame({
        "Date": [
            "2026-09-01",
            "2026-09-01",
            "2026-10-01",
            "2026-11-01",
            "2026-11-01",
        ],

        "Indicator": ["industrial"] * 5,

        "Value": [
            104, 108, 111, 115, 120
        ],

        "Available_Date": [
            "2026-10-15",
            "2026-11-20",
            "2026-11-15",
            "2026-10-20",
            "2026-12-15",
        ],

        "Kind": [
            "actual",
            "actual",
            "actual",
            "projection",
            "projection",
        ],

        "Scenario": ["baseline"] * 5,
    })


def store():

    return MacroVintageStore(
        fixture(),
        contracts_confirmed=True,
        allow_projections=True,
    )


def test_unconfirmed_contract():

    result = MacroVintageStore(
        fixture()
    ).snapshot("2026-10-01")

    assert result.empty


def test_future_revision_excluded():

    result = store().snapshot(
        "2026-10-01"
    )

    assert result["Value"].tolist() == [104]


def test_revision_available_later():

    result = store().snapshot(
        "2026-11-01"
    )

    assert result["Value"].tolist() == [
        108, 111
    ]


def test_projection_available_at_origin():

    result = store().snapshot(
        "2026-10-01",
        include_projections=True,
    )

    assert result["Value"].tolist() == [
        104, 115
    ]


def test_future_projection_revision_excluded():

    result = store().snapshot(
        "2026-11-01",
        include_projections=True,
    )

    projection = result[
        result["Kind"].eq("projection")
    ]

    assert projection["Value"].tolist() == [
        115
    ]


def test_projection_disabled():

    result = MacroVintageStore(
        fixture(),
        contracts_confirmed=True,
        allow_projections=False,
    ).snapshot(
        "2026-10-01",
        include_projections=True,
    )

    assert result["Kind"].eq("actual").all()


def test_conflicting_vintages():

    source = fixture()

    duplicate = source.iloc[:1].copy()

    duplicate["Value"] = 999

    with pytest.raises(ValueError):

        MacroVintageStore(
            pd.concat(
                [source, duplicate],
                ignore_index=True,
            )
        )


def test_invalid_indicator():

    source = fixture()

    source["Indicator"] = "invalid name!"

    with pytest.raises(ValueError):

        MacroVintageStore(source)


def test_nonfinite_values():

    source = fixture()

    source["Value"] = source["Value"].astype("float64")
    source.loc[0, "Value"] = float("inf")

    with pytest.raises(ValueError):

        MacroVintageStore(source)
