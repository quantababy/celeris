
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.evaluation import (
    attach_actuals,
    occurrence_metrics,
    common_cohort,
    evaluate_models,
)

from app.pipeline.forecasting.segmentation import (
    horizon_bands,
)


def fixture():

    return pd.DataFrame({

        "Origin": pd.Timestamp("2025-01-01"),

        "Target_Date": pd.to_datetime([
            "2025-02-01",
            "2025-03-01",
        ] * 2),

        "SKU_ID": "A",

        "Region": "India",

        "Horizon": [1, 2, 1, 2],

        "Model": [
            "naive",
            "naive",
            "seasonal_naive",
            "seasonal_naive",
        ],

        "Prediction": [
            100, 20, 90, np.nan
        ],

        "Method": [
            "naive",
            "naive",
            "seasonal_naive",
            "unavailable",
        ],

        "Actual": [
            100, 0, 100, 0
        ],
    })


def test_common_cohort():

    result = common_cohort(
        fixture(),
        ["naive", "seasonal_naive"],
    )

    assert len(result) == 2

    assert result["Horizon"].eq(1).all()


def test_coverage_metrics():

    result = evaluate_models(
        fixture()
    ).set_index("Model")

    assert result.at[
        "naive", "coverage"
    ] == 1

    assert result.at[
        "seasonal_naive", "coverage"
    ] == 0.5


def test_occurrence_false_positive_rate():

    result = occurrence_metrics(
        [100, 0, 100, 0],
        [100, 10, 0, 0],
    )

    assert result["true_positive"] == 1
    assert result["false_positive"] == 1
    assert result["true_negative"] == 1
    assert result["false_negative"] == 1

    assert result[
        "zero_false_positive_rate"
    ] == 0.5


def test_undefined_precision():

    result = occurrence_metrics(
        [100, 100],
        [0, 0],
    )

    assert result[
        "occurrence_precision"
    ] is None


def test_label_availability():

    source = fixture()

    labels = source.iloc[:2][[
        "Origin",
        "Target_Date",
        "SKU_ID",
        "Region",
        "Actual",
    ]]

    result = attach_actuals(
        source.drop(columns="Actual"),

        labels,

        label_delay_months=1,
    )

    assert result.iloc[0][
        "Label_Available_Date"
    ] == pd.Timestamp("2025-03-01")


def test_duplicate_labels_rejected():

    source = fixture()

    labels = source.iloc[:2][[
        "Origin",
        "Target_Date",
        "SKU_ID",
        "Region",
        "Actual",
    ]]

    labels = pd.concat(
        [labels, labels],
        ignore_index=True,
    )

    with pytest.raises(ValueError):

        attach_actuals(
            source.drop(columns="Actual"),

            labels,
        )


def test_horizon_bands():

    result = horizon_bands(
        pd.Series([1, 3, 4, 6, 7, 12, 13, 19])
    )

    assert result.tolist() == [
        "01-03",
        "01-03",
        "04-06",
        "04-06",
        "07-12",
        "07-12",
        "13-19",
        "13-19",
    ]


def test_invalid_horizon_rejected():

    with pytest.raises(ValueError):

        horizon_bands(
            pd.Series([20])
        )
