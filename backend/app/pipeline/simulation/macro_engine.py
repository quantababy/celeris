
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)

from app.pipeline.simulation.comparison import (
    scenario_comparison,
)


INVARIANT_MODELS = {
    "naive",
    "historical_mean",
    "seasonal_naive",
    "seasonal_trend",
    "croston",
    "croston_sba",
    "tsb",
}


def apply_frozen_policy(
    baseline,
    comparison,
):

    if baseline.empty:

        raise ValueError(
            "Empty baseline forecast"
        )

    if baseline.duplicated(
        FORECAST_KEYS
    ).any():

        raise ValueError(
            "Duplicate baseline forecast keys"
        )

    result = baseline.copy(
        deep=True
    )

    result["Baseline_Units"] = (
        result["Point_Forecast"]
    )

    result["Scenario_Units"] = (
        result["Baseline_Units"]
    )

    result["Scenario_Method"] = (
        "unsupported_model"
    )

    invariant = result[
        "Selected_Model"
    ].isin(
        INVARIANT_MODELS
    )

    result.loc[
        invariant,
        "Scenario_Method",
    ] = "macro_invariant_model"

    fixed = (

        result["Lifecycle_Fixed_Zero"]
        .fillna(False)
        .astype(bool)

        if "Lifecycle_Fixed_Zero" in result

        else pd.Series(
            False,
            index=result.index,
        )
    )

    if not result.loc[
        fixed,
        "Baseline_Units",
    ].eq(0).all():

        raise ValueError(
            "Invalid structural zero baseline"
        )

    changes = comparison.rename(
        columns={
            "Model": "Selected_Model",

            "Delta_Units":
                "_model_delta",
        }
    )

    keys = [
        *FORECAST_KEYS,
        "Selected_Model",
    ]

    if changes.duplicated(keys).any():

        raise ValueError(
            "Duplicate model response"
        )

    result = result.merge(

        changes[
            keys + ["_model_delta"]
        ],

        on=keys,

        how="left",

        validate="one_to_one",
    )

    delta = result[
        "_model_delta"
    ].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    if np.isinf(delta).any():

        raise ValueError(
            "Invalid model response"
        )

    responsive = (

        result["_model_delta"].notna()

        & ~fixed

        & ~invariant
    )

    result.loc[
        responsive,
        "Scenario_Units",
    ] = (

        result.loc[
            responsive,
            "Baseline_Units",
        ]

        + result.loc[
            responsive,
            "_model_delta",
        ]

    ).clip(lower=0)

    result.loc[
        responsive,
        "Scenario_Method",
    ] = "frozen_model_delta"

    result.loc[
        fixed,
        "Scenario_Units",
    ] = 0.0

    result.loc[
        fixed,
        "Scenario_Method",
    ] = "protected_structural_zero"

    # Unknown responses must not silently
    # become an assumed zero economic effect.

    unsupported = (

        result[
            "Scenario_Method"
        ].eq("unsupported_model")

        & ~fixed
    )

    result.loc[
        unsupported,
        "Scenario_Units",
    ] = np.nan

    result["Delta_Units"] = (

        result["Scenario_Units"]

        - result["Baseline_Units"]
    )

    result["Shock_Count"] = (

        result["Delta_Units"].notna()

        & result["Delta_Units"].ne(0)

    ).astype(int)

    result["Delta_Pct"] = (

        result["Delta_Units"]

        / result["Baseline_Units"].where(
            result["Baseline_Units"].gt(0)
        )

        * 100
    )

    # Baseline quantile estimates cannot be
    # relabeled as scenario-calibrated bounds.

    for column in [
        "Scenario_P10",
        "Scenario_P50",
        "Scenario_P90",
    ]:

        result[column] = np.nan

    result["Scenario_Interval_Status"] = (
        "not_recalibrated"
    )

    result = result.drop(
        columns="_model_delta"
    )

    reports = scenario_comparison(
        result
    )

    return {
        "records": result,

        **reports,

        "model_response_counts": (
            result["Scenario_Method"]
            .value_counts()
            .to_dict()
        ),

        "production_ready": False,
    }
