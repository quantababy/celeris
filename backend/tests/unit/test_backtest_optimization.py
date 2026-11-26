
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.optimization import (
    optimize_blend,
    predict_blend,
)


def fixture():

    records = []

    for origin in pd.to_datetime([
        "2024-01-01",
        "2024-02-01",
    ]):

        for horizon in [1, 2, 3]:

            target = origin + pd.DateOffset(
                months=horizon
            )

            for model, value in [
                ("lightgbm_tweedie", 80),
                ("lightgbm_hurdle", 120),
            ]:

                records.append({

                    "Origin": origin,

                    "Target_Date": target,

                    "SKU_ID": "A",

                    "Region": "India",

                    "Horizon": horizon,

                    "Model": model,

                    "Method": model,

                    "Prediction": value,

                    "Actual": 110,

                    "Label_Available_Date":
                        target,
                })

    return pd.DataFrame(records)


def optimize(source):

    return optimize_blend(
        source,
        as_of="2024-06-01",
        minimum_observations=4,
        minimum_origins=2,
    )


def test_optimal_weight():

    result = optimize(
        fixture()
    )

    assert result["status"] == "optimized"

    assert result["weights"] == {
        "lightgbm_tweedie": 0.25,
        "lightgbm_hurdle": 0.75,
    }

    assert result["score"] == 0


def test_insufficient_evidence():

    result = optimize_blend(
        fixture(),
        as_of="2024-02-01",
    )

    assert result[
        "status"
    ] == "insufficient_evidence"


def test_future_labels_do_not_change_weights():

    source = fixture()

    future = source.copy()

    future["Label_Available_Date"] = (
        pd.Timestamp("2025-01-01")
    )

    future["Actual"] = 999999

    changed = pd.concat(
        [source, future],
        ignore_index=True,
    )

    assert optimize(source) == optimize(
        changed
    )


def test_blend_prediction():

    source = fixture()

    result = predict_blend(
        source,

        {
            "lightgbm_tweedie": 0.25,
            "lightgbm_hurdle": 0.75,
        },
    )

    assert len(result) == 6

    assert result[
        "Prediction"
    ].eq(110).all()


def test_zero_weight_candidate_not_required():

    source = fixture()

    source = source.loc[
        source["Model"].eq(
            "lightgbm_hurdle"
        )
    ]

    result = predict_blend(
        source,

        {
            "lightgbm_tweedie": 0,
            "lightgbm_hurdle": 1,
        },
    )

    assert result[
        "Prediction"
    ].eq(120).all()


def test_invalid_weight_grid():

    with pytest.raises(ValueError):

        optimize_blend(
            fixture(),
            as_of="2024-06-01",
            weight_grid=[-0.5, 1.5],
        )
