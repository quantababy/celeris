
import pandas as pd
import pytest

from app.pipeline.features.hierarchy import (
    HierarchyFeatures,
)


def fixture():

    return pd.DataFrame({
        "Origin": pd.to_datetime(
            ["2026-10-01"] * 3
        ),

        "SKU_ID": ["A", "B", "C"],

        "Region": ["India"] * 3,

        "Product_Family": ["Brakes"] * 3,

        "lag_1": [100, 200, 300],
    })


def test_exclude_own_demand():

    result = HierarchyFeatures().transform(
        fixture()
    )

    assert result.iloc[0][
        "hierarchy_family_peer_mean"
    ] == 250


def test_peer_sum():

    result = HierarchyFeatures().transform(
        fixture()
    )

    assert result.iloc[0][
        "hierarchy_portfolio_peer_sum"
    ] == 500


def test_insufficient_peers():

    result = HierarchyFeatures().transform(
        fixture().iloc[:2]
    )

    assert result[
        "hierarchy_family_peer_mean"
    ].isna().all()


def test_missing_peer_not_zero():

    source = fixture()

    source.loc[1, "lag_1"] = None

    result = HierarchyFeatures().transform(
        source
    )

    assert result.iloc[0][
        "hierarchy_family_coverage"
    ] == pytest.approx(0.5)

    assert pd.isna(
        result.iloc[0][
            "hierarchy_family_peer_mean"
        ]
    )


def test_no_cross_origin_mixing():

    source = fixture()

    future = fixture()

    future["Origin"] = pd.Timestamp(
        "2026-11-01"
    )

    future["lag_1"] = 10000

    engine = HierarchyFeatures()

    first = engine.transform(source)

    extended = engine.transform(
        pd.concat(
            [source, future],
            ignore_index=True,
        )
    )

    pd.testing.assert_frame_equal(
        first.reset_index(drop=True),

        extended.iloc[:3]
        .reset_index(drop=True),

        check_dtype=False,
    )


def test_unknown_family_excluded():

    source = fixture()

    source["Product_Family"] = pd.NA

    result = HierarchyFeatures().transform(
        source
    )

    assert result[
        "hierarchy_family_peer_mean"
    ].isna().all()


def test_duplicate_keys_rejected():

    source = pd.concat(
        [fixture(), fixture()],
        ignore_index=True,
    )

    with pytest.raises(ValueError):

        HierarchyFeatures().transform(
            source
        )
