
from collections.abc import Callable

import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    validate_predictions,
    prepare_forecast_keys,
)

from app.pipeline.simulation.parity import (
    require_parity,
)


KEYS = [
    *FORECAST_KEYS,
    "Model",
]


class FrozenRescorer:

    def __init__(
        self,
        predict: Callable,
        supported_models,
        mutable_features,
        absolute_tolerance=1e-6,
        relative_tolerance=1e-7,
    ):

        if not callable(predict):

            raise TypeError(
                "Frozen predictor required"
            )

        self.predict = predict

        self.supported_models = set(
            supported_models
        )

        self.mutable_features = set(
            mutable_features
        )

        if not self.supported_models:

            raise ValueError(
                "No supported frozen models"
            )

        if any(

            not column.startswith("macro_")

            for column in self.mutable_features
        ):

            raise ValueError(
                "Only registered macro features "
                "may be modified"
            )

        self.tolerances = {
            "absolute_tolerance":
                absolute_tolerance,

            "relative_tolerance":
                relative_tolerance,
        }

    @staticmethod
    def align_features(frame):

        return prepare_forecast_keys(
            frame
        ).sort_values(
            FORECAST_KEYS
        ).reset_index(drop=True)

    def validate_features(
        self,
        baseline,
        scenario,
    ):

        baseline = self.align_features(
            baseline
        )

        scenario = self.align_features(
            scenario
        )

        if list(baseline.columns) != list(
            scenario.columns
        ):

            raise ValueError(
                "Scenario feature schema mismatch"
            )

        missing = (
            self.mutable_features
            - set(baseline.columns)
        )

        if missing:

            raise ValueError(
                "Registered macro features unavailable"
            )

        immutable = [

            column

            for column in baseline.columns

            if column not in self.mutable_features
        ]

        pd.testing.assert_frame_equal(

            baseline[immutable],

            scenario[immutable],

            check_exact=True,
        )

        for column in self.mutable_features:

            values = pd.to_numeric(
                scenario[column],
                errors="raise",
            ).to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            if np.isinf(values).any():

                raise ValueError(
                    "Infinite scenario feature"
                )

        return baseline, scenario

    def score(self, features):

        output = self.predict(
            features.copy(deep=True)
        )

        validate_predictions(output)

        models = set(
            output["Model"].unique()
        )

        if models != self.supported_models:

            raise ValueError(
                "Frozen model inventory mismatch"
            )

        expected = features[
            FORECAST_KEYS
        ].merge(

            pd.DataFrame({
                "Model": sorted(models)
            }),

            how="cross",
        )

        actual = output[KEYS]

        matched = expected.merge(

            actual,

            on=KEYS,

            how="outer",

            indicator=True,

            validate="one_to_one",
        )

        if not matched["_merge"].eq(
            "both"
        ).all():

            raise ValueError(
                "Frozen prediction key mismatch"
            )

        return output

    def run(
        self,
        baseline_features,
        scenario_features,
        reference_predictions,
    ):

        baseline, scenario = (
            self.validate_features(

                baseline_features,

                scenario_features,
            )
        )

        reference = reference_predictions.loc[

            reference_predictions[
                "Model"
            ].isin(
                self.supported_models
            )
        ].copy()

        restored = self.score(
            baseline
        )

        parity = require_parity(

            reference,

            restored,

            **self.tolerances,
        )

        scored = self.score(
            scenario
        )

        result = restored[
            KEYS + ["Prediction"]
        ].merge(

            scored[
                KEYS + ["Prediction"]
            ],

            on=KEYS,

            how="inner",

            suffixes=(
                "_baseline",
                "_scenario",
            ),

            validate="one_to_one",
        )

        result["Delta_Units"] = (

            result["Prediction_scenario"]

            - result["Prediction_baseline"]
        )

        result["Delta_Pct"] = (

            result["Delta_Units"]

            / result[
                "Prediction_baseline"
            ].where(

                result[
                    "Prediction_baseline"
                ].gt(0)
            )

            * 100
        )

        changed_columns = [

            column

            for column in sorted(
                self.mutable_features
            )

            if not baseline[column].equals(
                scenario[column]
            )
        ]

        if not changed_columns:

            require_parity(

                restored,

                scored,

                **self.tolerances,
            )

        return {
            "predictions": scored,

            "comparison": result,

            "parity": parity,

            "changed_features":
                changed_columns,

            "method":
                "frozen_model_rescoring",

            "production_ready":
                False,
        }
