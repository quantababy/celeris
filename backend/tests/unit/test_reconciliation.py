
import numpy as np
import pandas as pd
import pytest

from app.pipeline.reconciliation.hierarchy import (
    build_hierarchy,
)

from app.pipeline.reconciliation.bottom_up import (
    BottomUpReconciler,
)

from app.pipeline.reconciliation.weighted import (
    reconcile_weighted,
)

from app.pipeline.reconciliation.validation import (
    validate_coherence,
    validate_aggregate_report,
)


def fixture():

    return pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.Timestamp(
            "2026-11-01"
        ),

        "Horizon": 1,

        "SKU_ID": ["A", "B", "A"],

        "Region": [
            "India",
            "India",
            "Europe",
        ],

        "Product_Family": [
            "Brakes",
            "Motors",
            "Brakes",
        ],

        "Point_Forecast": [
            100.0, 200.0, 50.0
        ],

        "P10": [80.0, 160.0, 30.0],

        "P50": [100.0, 200.0, 50.0],

        "P90": [120.0, 240.0, 70.0],

        "Quantile_Method":
            "empirical_residual",
    })


def test_sparse_hierarchy():

    hierarchy = build_hierarchy(
        fixture()
    )

    assert hierarchy.matrix.shape[1] == 3

    assert hierarchy.matrix.nnz == 18


def test_bottom_up_portfolio():

    report = BottomUpReconciler().aggregate(
        fixture()
    )

    total = report.loc[
        report["Level"].eq("portfolio"),

        "Point_Forecast",
    ].iloc[0]

    assert total == 350


def test_family_totals():

    result = BottomUpReconciler().aggregate(
        fixture()
    )

    families = result.loc[
        result["Level"].eq("family"),

        "Point_Forecast",
    ]

    assert sorted(
        families.tolist()
    ) == [150, 200]


def test_region_totals():

    result = BottomUpReconciler().aggregate(
        fixture()
    )

    regions = result.loc[
        result["Level"].eq("region"),

        "Point_Forecast",
    ]

    assert sorted(
        regions.tolist()
    ) == [50, 300]


def test_missing_bottom_not_zero():

    source = fixture()

    source.loc[
        0,
        "Point_Forecast",
    ] = np.nan

    result = BottomUpReconciler().aggregate(
        source
    )

    portfolio = result.loc[
        result["Level"].eq("portfolio")
    ].iloc[0]

    assert pd.isna(
        portfolio["Point_Forecast"]
    )

    assert portfolio[
        "Coverage"
    ] == pytest.approx(2 / 3)


def test_quantile_scenarios_labeled():

    result = BottomUpReconciler().aggregate(
        fixture(),

        include_scenarios=True,
    )

    assert "Scenario_High" in result

    assert "P90" not in result

    assert result[
        "Uncertainty_Method"
    ].eq(
        "summed_marginal_scenarios"
    ).all()


def test_conflicting_family_rejected():

    source = fixture()

    source.loc[
        2,
        "Product_Family",
    ] = "Unknown"

    with pytest.raises(ValueError):

        build_hierarchy(source)


def test_weighted_reconciliation():

    hierarchy = build_hierarchy(
        fixture()
    )

    prior = np.array([
        50.0, 100.0, 200.0
    ])

    base = hierarchy.matrix @ prior

    bottom, aggregate, _ = (
        reconcile_weighted(
            hierarchy,
            base,
            prior,
        )
    )

    np.testing.assert_allclose(
        bottom,
        prior,

        atol=1e-5,
    )

    assert validate_coherence(
        hierarchy,

        bottom,

        aggregate,
    )["coherent"]


def test_inconsistent_base_forecasts():

    hierarchy = build_hierarchy(
        fixture()
    )

    prior = np.array([
        50.0, 100.0, 200.0
    ])

    base = hierarchy.matrix @ prior

    portfolio = hierarchy.nodes[
        "Level"
    ].eq("portfolio")

    base[
        portfolio.to_numpy()
    ] = 500

    bottom, aggregate, _ = (
        reconcile_weighted(
            hierarchy,
            base,
            prior,
        )
    )

    assert (bottom >= 0).all()

    assert validate_coherence(
        hierarchy,
        bottom,
        aggregate,
    )["coherent"]


def test_fixed_zero_preserved():

    hierarchy = build_hierarchy(
        fixture()
    )

    prior = np.array([
        50.0, 100.0, 200.0
    ])

    base = hierarchy.matrix @ prior

    bottom, _, _ = (
        reconcile_weighted(

            hierarchy,

            base,

            prior,

            fixed_zero=[
                True, False, False
            ],
        )
    )

    assert bottom[0] == 0


def test_incoherent_forecast_rejected():

    hierarchy = build_hierarchy(
        fixture()
    )

    bottom = np.array([
        50.0, 100.0, 200.0
    ])

    aggregate = (
        hierarchy.matrix @ bottom
    )

    aggregate[0] += 50

    with pytest.raises(ValueError):

        validate_coherence(
            hierarchy,

            bottom,

            aggregate,
        )


def test_aggregate_report_validation():

    source = fixture()

    aggregates = (
        BottomUpReconciler().aggregate(
            source
        )
    )

    assert validate_aggregate_report(
        source,
        aggregates,
    )
