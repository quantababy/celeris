
import numpy as np
import pandas as pd
import pytest

from app.pipeline.features.builder import (
    AdvancedFeatureBuilder,
)

from app.pipeline.features.registry import (
    FeatureRegistry,
)

from app.pipeline.features.artifacts import (
    FeatureArtifactStore,
)

from app.pipeline.forecasting.backtesting import (
    RollingBacktester,
)

from app.pipeline.forecasting.dataset_loader import (
    BacktestDatasetLoader,
)

from app.pipeline.forecasting.reports import (
    BacktestArtifactStore,
    BacktestRunner,
    persist_reports,
)


ORIGINS = [
    "2023-03-01",
    "2023-09-01",
    "2024-03-01",
    "2024-09-01",
    "2025-03-01",
]


@pytest.fixture(scope="module")
def history():

    dates = pd.date_range(
        "2019-01-01",
        periods=94,
        freq="MS",
    )

    return pd.concat([

        pd.DataFrame({

            "Date": dates,

            "SKU_ID": sku,

            "Region": "India",

            "Demand_Unconstrained": values,

            "demand_method": "observed_proxy",

            "row_status": "observed",
        })

        for sku, values in [

            (
                "TREND",
                100 + np.arange(94) * 2,
            ),

            (
                "SEASONAL",
                np.resize(
                    [
                        50, 70, 90, 110,
                        130, 150, 150, 130,
                        110, 90, 70, 50,
                    ],
                    94,
                ),
            ),

            (
                "INTERMITTENT",
                np.resize(
                    [0, 0, 120],
                    94,
                ),
            ),
        ]

    ], ignore_index=True)


@pytest.fixture(scope="module")
def config():

    return {
        "machine_learning": {

            "num_threads": 2,

            "tweedie": {
                "n_estimators": 20,

                "min_child_samples": 5,
            },

            "hurdle": {
                "n_estimators": 20,

                "min_child_samples": 5,
            },
        },

        "backtesting": {

            "origins": ORIGINS,

            "holdout_origin": ORIGINS[-1],

            "allow_provisional_experiments": True,

            "selection": {

                "minimum_observations": 12,

                "minimum_origins": 2,

                "minimum_coverage": 1.0,
            },

            "ablation": {
                "enabled": True,
            },

            "memory": {
                "maximum_training_rows":
                    100000,
            },
        },
    }


@pytest.fixture(scope="module")
def workspace(
    tmp_path_factory,
    history,
    config,
):

    root = tmp_path_factory.mktemp(
        "backtest_workspace"
    )

    master = pd.DataFrame({

        "SKU_ID": [
            "TREND",
            "SEASONAL",
            "INTERMITTENT",
        ],

        "Launch_Date": [
            "2019-01-01"
        ] * 3,

        "Product_Family": [
            "Brakes"
        ] * 3,
    })

    builder = AdvancedFeatureBuilder()

    training = builder.training(
        history,
        master,
        as_of="2026-10-01",
    )

    registry = FeatureRegistry()

    registry.register(training)

    store = FeatureArtifactStore(
        root,
        "synthetic_ws3",
    )

    store.write_json(
        "features/feature_registry.json",

        registry.export(),
    )

    midpoint = len(training) // 2

    for index, partition in enumerate([
        training.iloc[:midpoint],
        training.iloc[midpoint:],
    ]):

        store.write_parquet(
            "features/origin_features/"
            f"part-{index:05d}.parquet",

            partition,
        )

    for value in ORIGINS:

        origin = pd.Timestamp(value)

        end = origin + pd.DateOffset(
            months=19
        )

        labels = history.loc[
            history["Date"].gt(origin)

            & history["Date"].le(end),

            [
                "Date",
                "SKU_ID",
                "Region",
                "Demand_Unconstrained",
            ],
        ].copy()

        inference = builder.inference(
            history,
            master,

            labels[
                [
                    "Date",
                    "SKU_ID",
                    "Region",
                ]
            ],

            origin=origin,
        )

        labels = labels.rename(
            columns={
                "Date": "Target_Date",

                "Demand_Unconstrained":
                    "Actual",
            }
        )

        labels["Origin"] = origin

        prefix = (
            "features/backtests/"
            + origin.strftime("%Y-%m")
        )

        store.write_parquet(
            f"{prefix}/inference.parquet",

            inference,
        )

        store.write_parquet(
            f"{prefix}/labels.parquet",

            labels,
        )

    store.publish({
        "run_id": "synthetic_ws3",

        "stage": "WS3",

        "status":
            "completed_provisional",

        "ready_for_training": False,
    })

    return root


@pytest.fixture(scope="module")
def loader(
    workspace,
    config,
):

    return BacktestDatasetLoader(
        workspace,

        config=config["backtesting"],
    )


@pytest.fixture(scope="module")
def results(
    loader,
    history,
    config,
):

    return RollingBacktester(
        config=config
    ).run(
        loader,
        history,
    )


def test_partition_training_cutoff(loader):

    training = loader.training(
        "2023-03-01"
    )

    assert len(training) > 0

    assert training[
        "Target_Available_Date"
    ].le(
        pd.Timestamp("2023-03-01")
    ).all()

    assert training[
        "Origin"
    ].lt(
        pd.Timestamp("2023-03-01")
    ).all()


def test_training_row_guard(
    workspace,
):

    restricted = BacktestDatasetLoader(
        workspace,

        config={
            "allow_provisional_experiments": True,

            "memory": {
                "maximum_training_rows": 1,
            },
        },
    )

    with pytest.raises(MemoryError):

        restricted.training(
            "2023-03-01"
        )


def test_provisional_training_blocked(
    workspace,
):

    with pytest.raises(
        ValueError,
        match="Provisional",
    ):

        BacktestDatasetLoader(
            workspace
        )


def test_five_independent_folds(
    results,
):

    assert len(
        results["folds"]
    ) == 5

    cutoffs = [
        item["training_summary"][
            "training_cutoff"
        ]

        for item in results["folds"]
    ]

    assert cutoffs == ORIGINS


def test_prediction_row_accounting(
    results,
):

    predictions = results[
        "predictions"
    ]

    assert len(predictions) == (
        5 * 3 * 19 * 13
    )

    assert predictions[
        "Model"
    ].nunique() == 13

    assert not predictions.duplicated([
        "Origin",
        "Target_Date",
        "SKU_ID",
        "Region",
        "Horizon",
        "Model",
    ]).any()


def test_first_fold_selection_fallback(
    results,
):

    source = results["predictions"]

    selected = source.loc[
        source["Origin"].eq(
            pd.Timestamp(ORIGINS[0])
        )

        & source["Model"].eq(
            "selected_policy"
        )
    ]

    assert selected[
        "Selection_Level"
    ].eq(
        "explicit_fallback"
    ).all()


def test_holdout_predictions(
    results,
):

    source = results[
        "predictions"
    ]

    holdout = source.loc[
        source["Fold_Type"].eq(
            "holdout"
        )
    ]

    assert len(holdout) == (
        3 * 19 * 13
    )

    assert holdout["Origin"].eq(
        pd.Timestamp(ORIGINS[-1])
    ).all()


def test_selection_evidence_matures(
    results,
):

    source = results["predictions"]

    selected = source.loc[
        source["Model"].eq(
            "selected_policy"
        )

        & source["Fold_Type"].eq(
            "holdout"
        )
    ]

    assert selected[
        "Selection_Observations"
    ].gt(0).any()


def test_segment_reports_exist(
    results,
):

    metrics = results["metrics"]

    for name in [
        "portfolio",
        "by_origin",
        "by_horizon",
        "by_family",
        "by_region",
        "by_series",
        "by_demand_class",
        "holdout",
    ]:

        assert not metrics[name].empty


def test_macro_ablation_skipped(
    results,
):

    assert results[
        "ablation_predictions"
    ].empty

    assert all(
        fold["macro_ablation"]["status"]
        == "skipped"

        for fold in results["folds"]
    )


def test_report_persistence(
    results,
    tmp_path,
):

    store = BacktestArtifactStore(
        tmp_path,
        "test_backtest",
    )

    summary = persist_reports(
        store,
        results,
    )

    assert summary["fold_count"] == 5

    assert summary["candidate_count"] == 13

    manifest = store.publish({
        "run_id": "test_backtest",
        "status": "completed_provisional",
        "summary": summary,
    })

    assert (
        "forecasts/backtest_metrics.parquet"
        in manifest["artifacts"]
    )


    print("\nROLLING-ORIGIN BACKTEST SUMMARY")

    for fold in results["folds"]:

        print({
            "origin": fold["origin"],

            "fold_type": fold["fold_type"],

            "training_rows": fold["training_rows"],

            "evaluation_keys":
                fold["evaluation_keys"],

            "prediction_rows":
                fold["prediction_rows"],

            "duration_seconds": round(
                fold["duration_seconds"],
                3,
            ),
        })

    print("\nPORTFOLIO MODEL LEADERBOARD")

    portfolio = results[
        "metrics"
    ]["portfolio"]

    print(
        portfolio[[
            "Model",
            "coverage",
            "mae",
            "wape",
            "smape",
            "bias_pct",
            "zero_false_positive_rate",
        ]].sort_values(
            "wape",
            na_position="last",
        ).round(4).to_string(
            index=False
        )
    )

    print("\nFINAL HOLDOUT LEADERBOARD")

    holdout = results[
        "metrics"
    ]["holdout"]

    print(
        holdout[[
            "Model",
            "coverage",
            "mae",
            "wape",
            "bias_pct",
        ]].sort_values(
            "wape",
            na_position="last",
        ).round(4).to_string(
            index=False
        )
    )

    predictions = results[
        "predictions"
    ]

    selected = predictions.loc[
        predictions["Model"].eq(
            "selected_policy"
        )
    ]

    print("\nSELECTED MODEL DISTRIBUTION")

    print(
        selected.groupby([
            "Origin",
            "Selected_Model",
        ]).size().to_string()
    )

    print("\nMODEL SELECTION EVIDENCE")

    print(
        selected[[
            "Origin",
            "SKU_ID",
            "Horizon",
            "Selected_Model",
            "Selection_Level",
            "Selection_Observations",
            "Selection_Origins",
        ]].tail(20).to_string(
            index=False
        )
    )

    print("\nOPTIMIZED ENSEMBLE WEIGHTS")

    for fold in results["folds"]:

        print(
            fold["origin"],
            fold["blend_optimization"],
        )

    print("\nFINAL BACKTEST SUMMARY")

    print(summary)

    print("\nROLLING BACKTEST SMOKE TEST PASSED")


def test_missing_upstream_gate(
    tmp_path,
):

    result = BacktestRunner(
        output_dir=tmp_path
    ).run()

    assert result[
        "status"
    ] == "awaiting_upstream"

    assert not result[
        "ready_for_production"
    ]

    assert not result["artifacts"]
    