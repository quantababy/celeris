
from app.pipeline.forecasting.training import (
    MLForecastEngine,
)


def macro_ablation(
    training,
    inference,
    full_predictions,
    as_of,
    config,
    registry,
):

    definitions = registry["features"]

    macro_columns = [
        item["name"]

        for item in definitions

        if item["name"].startswith(
            "macro_"
        )
    ]

    if not macro_columns:

        return full_predictions.iloc[
            :0
        ].copy(), {
            "status": "skipped",
            "reason": "No registered macro features",
        }

    if training[
        macro_columns
    ].isna().all().all():

        return full_predictions.iloc[
            :0
        ].copy(), {
            "status": "skipped",
            "reason": "All macro features missing",
        }

    reduced_registry = {
        "features": [
            item

            for item in definitions

            if item["name"] not in macro_columns
        ]
    }

    reduced_registry["feature_count"] = len(
        reduced_registry["features"]
    )

    reduced_training = training.drop(
        columns=macro_columns
    )

    reduced_inference = inference.drop(
        columns=macro_columns
    )

    model = MLForecastEngine(
        config=config
    ).fit(
        reduced_training,
        as_of=as_of,
        registry=reduced_registry,
    )

    predictions = model.predict(
        reduced_inference
    )

    predictions = predictions.loc[
        predictions["Model"].isin([
            "lightgbm_tweedie",
            "lightgbm_hurdle",
        ])
    ].copy()

    predictions["Model"] += "_no_macro"

    predictions["Method"] = (
        predictions["Model"]
    )

    return predictions, {
        "status": "completed",

        "removed_features": len(
            macro_columns
        ),

        "remaining_features": len(
            reduced_registry["features"]
        ),

        "training_summary": model.summary,
    }
