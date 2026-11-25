
import numpy as np
import pandas as pd

from app.pipeline.features.builder import (
    AdvancedFeatureBuilder,
)


def history():

    frames = []

    for sku, base in [
        ("A", 100),
        ("B", 200),
        ("C", 300),
    ]:

        frames.append(
            pd.DataFrame({
                "Date": pd.date_range(
                    "2019-01-01",
                    periods=94,
                    freq="MS",
                ),

                "SKU_ID": sku,

                "Region": "India",

                "Demand_Unconstrained": (
                    np.arange(94) + base
                ),

                "demand_method": "observed_proxy",

                "row_status": "observed",
            })
        )

    return pd.concat(
        frames,
        ignore_index=True,
    )


def master():

    return pd.DataFrame({
        "SKU_ID": [
            "A", "B", "C", "NEW"
        ],

        "Launch_Date": [
            "2019-01-01",
            "2019-01-01",
            "2019-01-01",
            "2026-11-01",
        ],

        "EOL_Date": [
            None, None, None, None
        ],

        "Product_Family": [
            "Brakes"
        ] * 4,

        "Predecessor_SKU": [
            None, None, None, "A"
        ],
    })


def forecast_keys():

    return pd.DataFrame({
        "Date": pd.date_range(
            "2026-11-01",
            periods=19,
            freq="MS",
        ),

        "SKU_ID": ["A"] * 19,

        "Region": ["India"] * 19,
    })


def test_complete_training_builder():

    builder = AdvancedFeatureBuilder()

    result = builder.training(
        history(),
        master(),
        as_of="2025-03-01",
    )

    assert not result.empty

    assert result["Target_Date"].max() <= (
        pd.Timestamp("2025-03-01")
    )

    assert result["Target"].notna().all()

    assert result["Horizon"].max() == 19


def test_complete_inference_builder():

    builder = AdvancedFeatureBuilder()

    result = builder.inference(
        history(),
        master(),
        forecast_keys(),
        origin="2026-10-01",
    )

    assert len(result) == 19

    assert "Target" not in result

    assert result["lag_1"].eq(193).all()

    assert result["Target_Date"].max() == (
        pd.Timestamp("2028-05-01")
    )


def test_new_sku_without_history():

    keys = forecast_keys()

    keys["SKU_ID"] = "NEW"

    result = AdvancedFeatureBuilder().inference(
        history(),
        master(),
        keys,
        origin="2026-10-01",
    )

    assert len(result) == 19

    assert result["lag_1"].isna().all()

    assert result[
        "coldstart_insufficient_history"
    ].eq(1).all()


def test_model_feature_count():

    builder = AdvancedFeatureBuilder()

    result = builder.inference(
        history(),
        master(),
        forecast_keys(),
        origin="2026-10-01",
    )

    matrix = builder.model_matrix(
        result
    )

    assert len(matrix.columns) == 146


def test_future_demand_invariance():

    builder = AdvancedFeatureBuilder()

    source = history()

    first = builder.training(
        source,
        master(),
        as_of="2024-03-01",
    )

    modified = source.copy()

    modified.loc[
        modified["Date"].gt("2024-03-01"),
        "Demand_Unconstrained",
    ] = 999999

    second = builder.training(
        modified,
        master(),
        as_of="2024-03-01",
    )

    pd.testing.assert_frame_equal(
        first,
        second,
        check_dtype=False,
    )


def test_training_inference_feature_alignment():

    builder = AdvancedFeatureBuilder()

    training = builder.training(
        history(),
        master(),
        as_of="2025-03-01",
    )

    inference = builder.inference(
        history(),
        master(),
        forecast_keys(),
        origin="2026-10-01",
    )

    assert set(
        builder.model_matrix(training).columns
    ) == set(
        builder.model_matrix(inference).columns
    )
