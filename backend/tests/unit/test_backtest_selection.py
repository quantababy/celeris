
import numpy as np
import pandas as pd

from app.pipeline.forecasting.selection import (
    ModelSelector,
    mature_evidence,
)


def evidence():

    records = []

    for origin in pd.to_datetime([
        "2024-01-01",
        "2024-02-01",
    ]):

        for horizon in [1, 2, 3]:

            target = origin + pd.DateOffset(
                months=horizon
            )

            for model, prediction in [
                ("naive", 80),
                ("seasonal_naive", 100),
            ]:

                records.append({

                    "Origin": origin,

                    "Target_Date": target,

                    "SKU_ID": "A",

                    "Region": "India",

                    "Horizon": horizon,

                    "Model": model,

                    "Method": model,

                    "Prediction": prediction,

                    "Actual": 100,

                    "Label_Available_Date":
                        target,

                    "Demand_Class": "smooth",

                    "Product_Family": "Brakes",

                    "Horizon_Band": "01-03",
                })

    return pd.DataFrame(records)


def current():

    return pd.DataFrame([

        {
            "Origin": pd.Timestamp(
                "2024-06-01"
            ),

            "Target_Date": pd.Timestamp(
                "2024-07-01"
            ),

            "SKU_ID": "A",

            "Region": "India",

            "Horizon": 1,

            "Model": model,

            "Prediction": value,

            "Method": model,

            "Demand_Class": "smooth",

            "Product_Family": "Brakes",

            "Horizon_Band": "01-03",
        }

        for model, value in [
            ("naive", 80),
            ("seasonal_naive", 100),
        ]
    ])


def selector():

    return ModelSelector(
        minimum_observations=4,
        minimum_origins=2,
    )


def test_best_model_selected():

    result = selector().fit(
        evidence(),

        as_of="2024-06-01",
    ).predict(
        current()
    )

    assert result.iloc[0][
        "Selected_Model"
    ] == "seasonal_naive"

    assert result.iloc[0][
        "Selection_Level"
    ] == "series_horizon"


def test_future_labels_excluded():

    source = evidence()

    result = mature_evidence(
        source,
        "2024-03-01",
    )

    assert result[
        "Label_Available_Date"
    ].le(
        pd.Timestamp("2024-03-01")
    ).all()


def test_current_origin_excluded():

    source = evidence()

    result = mature_evidence(
        source,
        "2024-02-01",
    )

    assert result["Origin"].lt(
        pd.Timestamp("2024-02-01")
    ).all()


def test_future_error_invariance():

    source = evidence()

    future = source.copy()

    future["Label_Available_Date"] = (
        pd.Timestamp("2025-01-01")
    )

    future["Actual"] = 999999

    modified = pd.concat(
        [source, future],
        ignore_index=True,
    )

    first = selector().fit(
        source,
        "2024-06-01",
    ).predict(current())

    second = selector().fit(
        modified,
        "2024-06-01",
    ).predict(current())

    pd.testing.assert_frame_equal(
        first,
        second,
    )


def test_insufficient_history_fallback():

    result = ModelSelector(
        minimum_observations=100,
    ).fit(
        evidence(),

        "2024-06-01",
    ).predict(current())

    assert result.iloc[0][
        "Selection_Level"
    ] == "explicit_fallback"


def test_unavailable_selected_model_fallback():

    requested = current()

    mask = requested["Model"].eq(
        "seasonal_naive"
    )

    requested.loc[
        mask, "Prediction"
    ] = np.nan

    requested.loc[
        mask, "Method"
    ] = "unavailable"

    result = selector().fit(
        evidence(),

        "2024-06-01",
    ).predict(requested)

    assert result.iloc[0][
        "Selected_Model"
    ] == "naive"


def test_incomplete_coverage_not_ranked():

    source = evidence()

    mask = (
        source["Model"].eq("seasonal_naive")

        & source["Horizon"].eq(3)
    )

    source.loc[
        mask, "Prediction"
    ] = np.nan

    source.loc[
        mask, "Method"
    ] = "unavailable"

    result = selector().fit(
        source,

        "2024-06-01",
    ).predict(current())

    assert result.iloc[0][
        "Selected_Model"
    ] == "naive"


def test_all_zero_demand_uses_mae():

    source = evidence()

    source["Actual"] = 0

    result = selector().fit(
        source,

        "2024-06-01",
    ).predict(current())

    assert result.iloc[0][
        "Selection_Metric"
    ] == "mae"
