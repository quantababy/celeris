
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    month_start,
    validate_predictions,
)

from app.pipeline.forecasting.evaluation import (
    evaluate_models,
    common_cohort,
)


LEVELS = (
    (
        "series_horizon",
        ["SKU_ID", "Region", "Horizon_Band"],
    ),

    (
        "demand_horizon",
        ["Demand_Class", "Horizon_Band"],
    ),

    (
        "family_horizon",
        ["Product_Family", "Horizon_Band"],
    ),

    (
        "horizon",
        ["Horizon_Band"],
    ),

    (
        "portfolio",
        [],
    ),
)


def mature_evidence(
    scored,
    as_of,
):

    cutoff = month_start(as_of)

    origin = pd.to_datetime(
        scored["Origin"],
        errors="raise",
    )

    available = pd.to_datetime(
        scored["Label_Available_Date"],
        errors="raise",
    )

    actual = pd.to_numeric(
        scored["Actual"],
        errors="raise",
    )

    return scored.loc[
        origin.lt(cutoff)

        & available.le(cutoff)

        & np.isfinite(actual)

        & actual.ge(0)
    ].copy()


class ModelSelector:

    def __init__(
        self,
        minimum_observations=24,
        minimum_origins=2,
        minimum_coverage=1.0,
        primary_metric="wape",
        fallback_model="seasonal_naive",
        horizon_boundaries=None,
    ):

        if min(
            minimum_observations,
            minimum_origins,
        ) < 1:

            raise ValueError(
                "Invalid selection evidence thresholds"
            )

        if not 0 < minimum_coverage <= 1:

            raise ValueError(
                "Invalid minimum coverage"
            )

        if primary_metric not in {
            "wape",
            "mae",
            "rmse",
        }:

            raise ValueError(
                "Unsupported selection metric"
            )

        self.minimum_observations = (
            minimum_observations
        )

        self.minimum_origins = minimum_origins

        self.minimum_coverage = (
            minimum_coverage
        )

        self.primary_metric = primary_metric

        self.fallback = fallback_model

        self.tables = {}

        self.as_of = None

    def rank(
        self,
        group,
    ):

        cohort = group[
            FORECAST_KEYS
        ].drop_duplicates()

        denominator = len(cohort)

        if denominator < self.minimum_observations:

            return None

        if cohort["Origin"].nunique() < (
            self.minimum_origins
        ):

            return None

        eligible = []

        for model, rows in group.groupby(
            "Model"
        ):

            available = rows.loc[
                rows["Prediction"].notna()

                & np.isfinite(
                    rows["Prediction"]
                )

                & rows["Prediction"].ge(0)
            ]

            if (
                len(available) / denominator
                >= self.minimum_coverage

                and available["Origin"].nunique()
                >= self.minimum_origins
            ):

                eligible.append(model)

        if not eligible:

            return None

        shared = common_cohort(
            group,
            eligible,
        )

        shared_keys = shared[
            FORECAST_KEYS
        ].drop_duplicates()

        if (
            len(shared_keys)
            < self.minimum_observations

            or shared_keys["Origin"].nunique()
            < self.minimum_origins
        ):

            return None

        report = evaluate_models(
            shared
        )

        if report.empty:

            return None

        metric = self.primary_metric

        if report[metric].isna().all():

            metric = "mae"

        report = report.loc[
            report[metric].notna()
        ].copy()

        if report.empty:

            return None

        report["absolute_bias"] = (
            report["bias_units"].abs()
        )

        report = report.sort_values(
            [
                metric,
                "absolute_bias",
                "Model",
            ],

            ascending=True,
            kind="stable",
        )

        winner = report.iloc[0]

        return {
            "model": str(
                winner["Model"]
            ),

            "metric": metric,

            "score": float(
                winner[metric]
            ),

            "observations": len(
                shared_keys
            ),

            "origins": int(
                shared_keys["Origin"].nunique()
            ),

            "candidate_count": len(
                report
            ),
        }

    def fit(
        self,
        scored,
        as_of,
    ):

        self.as_of = month_start(as_of)

        self.tables = {}

        evidence = mature_evidence(
            scored,
            as_of=self.as_of,
        )

        for level, columns in LEVELS:

            table = {}

            if columns:

                groups = evidence.groupby(
                    columns,
                    dropna=False,
                    sort=False,
                )

            else:

                groups = [((), evidence)]

            for key, group in groups:

                if not isinstance(key, tuple):

                    key = (key,)

                if any(
                    pd.isna(value)
                    for value in key
                ):

                    continue

                result = self.rank(
                    group
                )

                if result is not None:

                    table[key] = result

            self.tables[level] = table

        return self

    def predict(
        self,
        candidates,
    ):

        if self.as_of is None:

            raise RuntimeError(
                "Model selector not fitted"
            )

        validate_predictions(
            candidates
        )

        if not pd.to_datetime(
            candidates["Origin"]
        ).eq(self.as_of).all():

            raise ValueError(
                "Selection origin mismatch"
            )

        records = []

        for key, group in candidates.groupby(
            FORECAST_KEYS,
            sort=False,
        ):

            row = group.iloc[0]

            available = group.loc[
                group["Prediction"].notna()
            ].set_index("Model")

            winner = None
            evidence = None
            chosen_level = "unavailable"

            for level, columns in LEVELS:

                segment = tuple(
                    row[column]
                    for column in columns
                )

                result = self.tables[
                    level
                ].get(segment)

                if result is None:

                    continue

                model = result["model"]

                if model in available.index:

                    winner = model

                    evidence = result

                    chosen_level = level

                    break

            if winner is None:

                for model in (
                    self.fallback,
                    "naive",
                    "coldstart",
                ):

                    if model in available.index:

                        winner = model

                        chosen_level = (
                            "explicit_fallback"
                        )

                        break

            prediction = (
                float(
                    available.at[
                        winner,
                        "Prediction",
                    ]
                )
                if winner is not None
                else np.nan
            )

            records.append({
                **dict(
                    zip(FORECAST_KEYS, key)
                ),

                "Model": "selected_policy",

                "Prediction": prediction,

                "Method": (
                    f"selected_{winner}"
                    if winner is not None
                    else "unavailable"
                ),

                "Selected_Model": winner,

                "Selection_Level": chosen_level,

                "Selection_Metric": (
                    evidence["metric"]
                    if evidence
                    else None
                ),

                "Selection_Score": (
                    evidence["score"]
                    if evidence
                    else None
                ),

                "Selection_Observations": (
                    evidence["observations"]
                    if evidence
                    else 0
                ),

                "Selection_Origins": (
                    evidence["origins"]
                    if evidence
                    else 0
                ),
            })

        result = pd.DataFrame(records)

        validate_predictions(result)

        return result
