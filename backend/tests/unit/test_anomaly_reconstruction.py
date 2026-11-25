
import pandas as pd
import pytest

from app.pipeline.anomalies.stockouts import (
    StockoutEngine,
)

from app.pipeline.anomalies.reconstruction import (
    DemandReconstructor,
)


def grid():

    return pd.DataFrame({
        "Date": pd.to_datetime([
            "2026-01-01",
            "2026-02-01",
        ]),

        "SKU_ID": ["A", "A"],
        "Region": ["India", "India"],

        "Units_Observed": [100, 120],

        "row_status": [
            "observed",
            "observed",
        ],
    })


def accounting():

    source = pd.DataFrame({
        "Date": ["2026-01-01"],

        "SKU_ID": ["A"],
        "Region": ["India"],

        "Shipped_Units": [100],
        "Backordered_Units": [40],
        "Lost_Sales": [30],
        "Carried_In_Backlog": [10],
    })

    return StockoutEngine().analyze(
        source
    )


def reconstruct(df=None, stock=None):

    if df is None:
        df = grid()

    if stock is None:
        stock = accounting()

    return DemandReconstructor(
        contracts_confirmed=True
    ).reconstruct(
        df,
        stock,
    )


def test_adjusted_demand():

    result = reconstruct()

    assert result.iloc[0][
        "Demand_Unconstrained"
    ] == 160

    assert result.iloc[0][
        "Demand_Adjustment"
    ] == 60


def test_observed_demand_preserved():

    result = reconstruct()

    assert result.iloc[0][
        "Units_Observed"
    ] == 100


def test_no_stockout_uses_observed_proxy():

    result = reconstruct()

    assert result.iloc[1][
        "Demand_Unconstrained"
    ] == 120

    assert result.iloc[1][
        "demand_method"
    ] == "observed_proxy"


def test_unverified_contract_blocks_adjustment():

    result = DemandReconstructor().reconstruct(
        grid(),
        accounting(),
    )

    assert pd.isna(
        result.iloc[0][
            "Demand_Unconstrained"
        ]
    )


def test_shipment_mismatch():

    df = grid()

    df.loc[0, "Units_Observed"] = 90

    result = reconstruct(df=df)

    assert pd.isna(
        result.iloc[0][
            "Demand_Unconstrained"
        ]
    )

    assert "do not reconcile" in (
        result.iloc[0]["reconstruction_issue"]
    )


def test_unknown_preserved():

    df = grid()

    df.loc[1, "Units_Observed"] = None
    df.loc[1, "row_status"] = "unknown"

    result = reconstruct(df=df)

    assert pd.isna(
        result.iloc[1][
            "Demand_Unconstrained"
        ]
    )


def test_structural_preserved():

    df = grid()

    df.loc[0, "Units_Observed"] = None
    df.loc[0, "row_status"] = "structural"

    result = reconstruct(df=df)

    assert result.iloc[0][
        "demand_method"
    ] == "structural"

    assert pd.isna(
        result.iloc[0][
            "Demand_Unconstrained"
        ]
    )


def test_invalid_accounting_not_imputed():

    stock = accounting()

    stock["stockout_accounting_status"] = (
        "invalid"
    )

    result = reconstruct(stock=stock)

    assert pd.isna(
        result.iloc[0][
            "Demand_Unconstrained"
        ]
    )


def test_unmatched_stockout_rejected():

    stock = accounting()

    stock["Date"] = pd.Timestamp(
        "2025-01-01"
    )

    with pytest.raises(
        ValueError,
        match="outside the demand grid",
    ):

        reconstruct(stock=stock)


def test_input_dataframe_unchanged():

    df = grid()

    original = df.copy(deep=True)

    reconstruct(df=df)

    pd.testing.assert_frame_equal(
        df,
        original,
    )
