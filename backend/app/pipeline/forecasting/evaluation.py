
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    validate_predictions,
)

from app.pipeline.forecasting.metrics import (
    point_metrics,
)


LABEL_KEYS = [
    "Origin",
    "Target_Date",
    "SKU_ID",
    "Region",
]


def attach_actuals(
    predictions,
    labels,
    label_delay_months=0,
):

    validate_predictions(
        predictions
    )

    if label_delay_months < 0:

        raise ValueError(
            "Invalid label availability delay"
        )

    actuals = labels.copy()

    for column in (
        "Origin",
        "Target_Date",
    ):

        actuals[column] = pd.to_datetime(
            actuals[column],
            errors="raise",
        ).dt.to_period("M").dt.to_timestamp()

    for column in (
        "SKU_ID",
        "Region",
    ):

        actuals[column] = (
            actuals[column]
            .astype("string")
            .str.strip()
        )

    if actuals[LABEL_KEYS].isna().any().any():

        raise ValueError(
            "Missing evaluation label keys"
        )

    if actuals.duplicated(
        LABEL_KEYS
    ).any():

        raise ValueError(
            "Duplicate evaluation labels"
        )

    actuals["Actual"] = pd.to_numeric(
        actuals["Actual"],
        errors="raise",
    )

    invalid = (
        actuals["Actual"].notna()

        & (
            ~np.isfinite(actuals["Actual"])

            | actuals["Actual"].lt(0)
        )
    )

    if invalid.any():

        raise ValueError(
            "Invalid evaluation demand"
        )

    if "Label_Available_Date" in actuals:

        actuals["Label_Available_Date"] = (
            pd.to_datetime(
                actuals["Label_Available_Date"],
                errors="raise",
            )
        )

    else:

        actuals["Label_Available_Date"] = (
            actuals["Target_Date"]
            + pd.DateOffset(
                months=label_delay_months
            )
        )

    if (
        actuals["Label_Available_Date"]
        .lt(actuals["Target_Date"])
        .any()
    ):

        raise ValueError(
            "Premature evaluation label availability"
        )

    return predictions.merge(
        actuals[
            [
                *LABEL_KEYS,
                "Actual",
                "Label_Available_Date",
            ]
        ],

        on=LABEL_KEYS,
        how="left",
        validate="many_to_one",
    )


def occurrence_metrics(
    actual,
    predicted,
    threshold=0.5,
):

    if not np.isfinite(threshold) or threshold <= 0:

        raise ValueError(
            "Invalid occurrence threshold"
        )

    a = np.asarray(actual, dtype=float)
    p = np.asarray(predicted, dtype=float)

    if a.ndim != 1 or a.shape != p.shape:

        raise ValueError(
            "Occurrence arrays must align"
        )

    valid = (
        np.isfinite(a)
        & np.isfinite(p)
        & (a >= 0)
        & (p >= 0)
    )

    observed = a[valid] > 0

    forecast = p[valid] >= threshold

    tp = int((observed & forecast).sum())

    fp = int((~observed & forecast).sum())

    tn = int((~observed & ~forecast).sum())

    fn = int((observed & ~forecast).sum())

    def ratio(numerator, denominator):

        return (
            numerator / denominator
            if denominator
            else None
        )

    return {
        "true_positive": tp,
        "false_positive": fp,
        "true_negative": tn,
        "false_negative": fn,

        "occurrence_precision":
            ratio(tp, tp + fp),

        "occurrence_recall":
            ratio(tp, tp + fn),

        "zero_false_positive_rate":
            ratio(fp, fp + tn),
    }


def common_cohort(
    scored,
    models,
):

    models = tuple(
        dict.fromkeys(models)
    )

    if not models:

        return scored.iloc[:0].copy()

    candidates = scored.loc[
        scored["Model"].isin(models)
    ].copy()

    predictions = pd.to_numeric(
        candidates["Prediction"],
        errors="raise",
    )

    actuals = pd.to_numeric(
        candidates["Actual"],
        errors="raise",
    )

    valid = candidates.loc[
        np.isfinite(predictions)
        & predictions.ge(0)
        & np.isfinite(actuals)
        & actuals.ge(0)
    ]

    if valid.duplicated(
        FORECAST_KEYS + ["Model"]
    ).any():

        raise ValueError(
            "Duplicate common-cohort predictions"
        )

    counts = (
        valid.groupby(
            FORECAST_KEYS,
            dropna=False,
        )["Model"]
        .nunique()
        .reset_index(name="_model_count")
    )

    keys = counts.loc[
        counts["_model_count"].eq(
            len(models)
        ),
        FORECAST_KEYS,
    ]

    return valid.merge(
        keys,
        on=FORECAST_KEYS,
        how="inner",
        validate="many_to_one",
    )


def evaluate_models(
    scored,
    group_columns=(),
    occurrence_threshold=0.5,
):

    grouping = [
        *group_columns,
        "Model",
    ]

    records = []

    for key, group in scored.groupby(
        grouping,
        sort=True,
        dropna=False,
    ):

        if not isinstance(key, tuple):

            key = (key,)

        metrics = point_metrics(
            group["Actual"],
            group["Prediction"],

            scale=(
                group["MASE_Scale"]
                if "MASE_Scale" in group
                else None
            ),
        )

        occurrence = occurrence_metrics(
            group["Actual"],
            group["Prediction"],
            threshold=occurrence_threshold,
        )

        records.append({
            **dict(zip(grouping, key)),
            **metrics,
            **occurrence,
        })

    return pd.DataFrame(records)
