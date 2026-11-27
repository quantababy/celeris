
import pandas as pd
import pytest

from app.pipeline.anomalies.stockouts import (
    StockoutEngine,
)

from app.pipeline.anomalies.reconstruction import (
    DemandReconstructor,
)

from app.pipeline.product_intelligence.stockout_analytics import (
    StockoutAnalytics,
)


def reconstructed(
    confirmed=True,
    lost_sales=30,
    backordered=40,
    carried_in=10,
):

    grid = pd.DataFrame({

        "Date": pd.date_range(
            "2026-01-01",
            periods=2,
            freq="MS",
        ),

        "SKU_ID": "A",

        "Region": "India",

        "Units_Observed": [
            100,
            120,
        ],

        "row_status": "observed",
    })

    source = pd.DataFrame({

        "Date": ["2026-01-01"],

        "SKU_ID": ["A"],

        "Region": ["India"],

        "Shipped_Units": [100],

        "Backordered_Units": [
            backordered
        ],

        "Lost_Sales": [
            lost_sales
        ],

        "Carried_In_Backlog": [
            carried_in
        ],
    })

    accounting = StockoutEngine().analyze(
        source
    )

    result = DemandReconstructor(

        contracts_confirmed=confirmed,

    ).reconstruct(

        grid,

        accounting,
    )

    # Explicit analytical test fixture for the
    # downstream anomaly resolver output.
    result["final_anomaly"] = "none"

    if (
        confirmed
        and (backordered > 0 or lost_sales > 0)
    ):

        result.loc[
            0,
            "final_anomaly",
        ] = "A13"

    return result


def test_confirmed_stockout():

    output = StockoutAnalytics().run(
        reconstructed()
    )

    assert output["summary"][
        "confirmed_stockout_rows"
    ] == 1


def test_lost_sales_separate_from_adjustment():

    summary = StockoutAnalytics().run(
        reconstructed()
    )["summary"]

    assert summary[
        "accounting_lost_sales_units"
    ] == 30

    assert summary[
        "net_demand_adjustment"
    ] == 60


def test_paired_demand_totals():

    summary = StockoutAnalytics().run(
        reconstructed()
    )["summary"]

    assert summary[
        "observed_comparable_units"
    ] == 220

    assert summary[
        "unconstrained_comparable_units"
    ] == 280


def test_negative_adjustment():

    summary = StockoutAnalytics().run(

        reconstructed(

            lost_sales=0,

            backordered=0,

            carried_in=80,
        )

    )["summary"]

    assert summary[
        "accounting_net_adjustment"
    ] == -80

    assert summary[
        "negative_accounting_adjustments"
    ] == -80

    assert summary[
        "confirmed_stockout_rows"
    ] == 0


def test_unconfirmed_stockout():

    summary = StockoutAnalytics().run(

        reconstructed(
            confirmed=False
        )

    )["summary"]

    assert summary[
        "confirmed_stockout_rows"
    ] == 0

    assert summary[
        "unconfirmed_stockout_rows"
    ] == 1

    assert summary[
        "accounting_lost_sales_units"
    ] is None


def test_no_accounting_evidence():

    summary = StockoutAnalytics().run(
        reconstructed()
    )["summary"]

    assert summary[
        "no_accounting_evidence_rows"
    ] == 1


def test_unknown_demand_coverage():

    summary = StockoutAnalytics().run(

        reconstructed(
            confirmed=False
        )

    )["summary"]

    assert summary[
        "unknown_demand_rows"
    ] == 1

    assert summary[
        "demand_coverage"
    ] == 0.5


def test_invalid_accounting():

    frame = reconstructed()

    frame.loc[
        0,
        "stockout_accounting_status",
    ] = "invalid"

    frame.loc[
        0,
        "Demand_Unconstrained",
    ] = pd.NA

    summary = StockoutAnalytics().run(
        frame
    )["summary"]

    assert summary[
        "invalid_accounting_rows"
    ] == 1

    assert summary[
        "confirmed_stockout_rows"
    ] == 0


def test_structural_exclusion():

    frame = reconstructed()

    frame.loc[
        1,
        "row_status",
    ] = "structural"

    summary = StockoutAnalytics().run(
        frame
    )["summary"]

    assert summary[
        "structural_rows"
    ] == 1

    assert summary[
        "active_rows"
    ] == 1


def test_string_false_not_true():

    frame = reconstructed()

    frame["stockout_detected"] = (
        frame["stockout_detected"]
        .astype("string")
    )

    frame.loc[
        0,
        "stockout_detected",
    ] = "False"

    summary = StockoutAnalytics().run(
        frame
    )["summary"]

    assert summary[
        "confirmed_stockout_rows"
    ] == 0


def test_invalid_boolean_rejected():

    frame = reconstructed()

    frame["stockout_detected"] = (
        frame["stockout_detected"]
        .astype("string")
    )

    frame.loc[
        0,
        "stockout_detected",
    ] = "invalid"

    with pytest.raises(ValueError):

        StockoutAnalytics().run(
            frame
        )


def test_no_verified_stockout_probability():

    summary = StockoutAnalytics().run(
        reconstructed()
    )["summary"]

    assert summary[
        "stockout_probability"
    ] is None

    assert not summary[
        "lost_sales_coverage_verified"
    ]


def test_review_queue():

    result = StockoutAnalytics().run(
        reconstructed()
    )

    assert len(result["review"]) == 1

    assert result["review"].iloc[0][
        "stockout_category"
    ] == "confirmed_stockout"


def test_monthly_reporting():

    result = StockoutAnalytics().run(
        reconstructed()
    )

    assert len(result["monthly"]) == 2

    assert result["monthly"].iloc[0][
        "net_demand_adjustment"
    ] == 60


def test_original_history_immutable():

    frame = reconstructed()

    original = frame.copy(deep=True)

    StockoutAnalytics().run(frame)

    pd.testing.assert_frame_equal(
        frame,
        original,
    )
