
import pandas as pd
import pytest

from app.pipeline.features.contracts import (
    prepare_history,
    dense_history,
)


def fixture():

    return pd.DataFrame({
        "Date": [
            "2026-01-01",
            "2026-03-01",
            "2026-04-01",
        ],

        "SKU_ID": ["0001"] * 3,
        "Region": ["India"] * 3,

        "Demand_Unconstrained": [
            100, 120, 0
        ],

        "demand_method": [
            "observed_proxy",
            "stockout_accounting",
            "inferred_zero",
        ],

        "row_status": [
            "observed",
            "observed",
            "true_zero",
        ],
    })


def test_identifier_preserved():

    result = prepare_history(
        fixture()
    )

    assert result.iloc[0]["SKU_ID"] == "0001"


def test_inferred_zero_excluded():

    result = prepare_history(
        fixture()
    )

    assert pd.isna(
        result.iloc[-1]["history_demand"]
    )


def test_accounting_adjustment_included():

    result = prepare_history(
        fixture()
    )

    assert result.iloc[1][
        "history_demand"
    ] == 120


def test_dense_calendar():

    result = dense_history(
        prepare_history(fixture())
    )

    assert len(result) == 4

    assert result.iloc[1]["Date"] == (
        pd.Timestamp("2026-02-01")
    )

    assert pd.isna(
        result.iloc[1]["history_demand"]
    )


def test_duplicate_keys_rejected():

    df = fixture()

    df = pd.concat(
        [df, df.iloc[:1]],
        ignore_index=True,
    )

    with pytest.raises(
        ValueError,
        match="Duplicate historical",
    ):

        prepare_history(df)


def test_negative_demand_excluded():

    df = fixture()

    df.loc[0, "Demand_Unconstrained"] = -100

    result = prepare_history(df)

    assert pd.isna(
        result.iloc[0]["history_demand"]
    )
