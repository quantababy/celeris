
import numpy as np
import pandas as pd
import pytest

from app.pipeline.drivers.builder import (
    MacroFeatureBuilder,
)

from app.pipeline.features.leakage import (
    LeakageValidator,
)


def fixture():

    rng = np.random.default_rng(42)

    dates = pd.date_range(
        "2019-01-01",
        periods=94,
        freq="MS",
    )

    values = (
        100
        + np.cumsum(
            rng.normal(
                0, 3, len(dates)
            )
        )
    )

    macro = pd.DataFrame({
        "Date": dates,

        "Indicator": "industrial",

        "Value": values,

        "Available_Date": (
            dates + pd.Timedelta(days=20)
        ),

        "Kind": "actual",
    })

    demand = pd.Series(
        1000 + values,

        index=dates,
    )

    direct = pd.DataFrame({
        "Origin": pd.to_datetime([
            "2025-03-01",
            "2025-03-01",
            "2025-03-01",
        ]),

        "Target_Date": pd.to_datetime([
            "2025-04-01",
            "2025-05-01",
            "2025-04-01",
        ]),

        "SKU_ID": ["A", "A", "B"],

        "Region": ["India"] * 3,

        "Horizon": [1, 2, 1],

        "history_cutoff": pd.to_datetime(
            ["2025-03-01"] * 3
        ),

        "lag_1": [100, 100, 200],
    })

    return macro, demand, direct


def config(confirmed=True):

    return {
        "availability": {
            "contracts_confirmed":
                confirmed,

            "allow_projections": False,
        },

        "indicators": [
            "industrial"
        ],
    }


def test_macro_merge_preserves_keys():

    macro, demand, direct = fixture()

    result, report = MacroFeatureBuilder(
        macro,
        config=config(),
    ).build(
        direct,
        demand,
    )

    assert len(result) == len(direct)

    assert result["SKU_ID"].tolist() == (
        direct["SKU_ID"].tolist()
    )

    assert not report.empty


def test_macro_feature_count():

    macro, demand, direct = fixture()

    result, _ = MacroFeatureBuilder(
        macro,
        config=config(),
    ).build(
        direct,
        demand,
    )

    features = [
        column
        for column in result
        if column.startswith("macro_")
    ]

    assert len(features) == 55


def test_shared_origin_features():

    macro, demand, direct = fixture()

    result, _ = MacroFeatureBuilder(
        macro,
        config=config(),
    ).build(
        direct,
        demand,
    )

    assert result[
        "macro_industrial_level_lag_0"
    ].nunique() == 1


def test_unverified_macro_excluded():

    macro, demand, direct = fixture()

    result, report = MacroFeatureBuilder(
        macro,
        config=config(False),
    ).build(
        direct,
        demand,
    )

    assert report.empty

    assert result[
        "macro_industrial_level_lag_0"
    ].isna().all()

    assert result[
        "macro_industrial_level_lag_0_available"
    ].eq(0).all()


def test_future_revision_invariance():

    macro, demand, direct = fixture()

    first, first_report = (
        MacroFeatureBuilder(
            macro,
            config=config(),
        ).build(
            direct,
            demand,
        )
    )

    revised = macro.iloc[[0]].copy()

    revised["Value"] = 999999

    revised["Available_Date"] = (
        "2026-12-01"
    )

    modified = pd.concat(
        [macro, revised],
        ignore_index=True,
    )

    second, second_report = (
        MacroFeatureBuilder(
            modified,
            config=config(),
        ).build(
            direct,
            demand,
        )
    )

    pd.testing.assert_frame_equal(
        first,
        second,
        check_dtype=False,
    )

    pd.testing.assert_frame_equal(
        first_report,
        second_report,
        check_dtype=False,
    )


def test_future_demand_invariance():

    macro, demand, direct = fixture()

    builder = MacroFeatureBuilder(
        macro,
        config=config(),
    )

    first, first_report = (
        builder.build(
            direct,
            demand,
        )
    )

    modified = demand.copy()

    modified.loc[
        modified.index > "2025-03-01"
    ] = 999999

    second, second_report = (
        builder.build(
            direct,
            modified,
        )
    )

    pd.testing.assert_frame_equal(
        first,
        second,
    )

    pd.testing.assert_frame_equal(
        first_report,
        second_report,
    )


def test_leakage_validator_compatibility():

    macro, demand, direct = fixture()

    result, _ = MacroFeatureBuilder(
        macro,
        config=config(),
    ).build(
        direct,
        demand,
    )

    validation = (
        LeakageValidator().validate(
            result
        )
    )

    assert validation["status"] == "passed"


def test_duplicate_macro_features_rejected():

    macro, demand, direct = fixture()

    builder = MacroFeatureBuilder(
        macro,
        config=config(),
    )

    result, _ = builder.build(
        direct,
        demand,
    )

    with pytest.raises(ValueError):

        builder.build(
            result,
            demand,
        )
