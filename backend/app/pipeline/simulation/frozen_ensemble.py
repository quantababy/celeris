
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    validate_predictions,
)

from app.pipeline.forecasting.ensemble import (
    ForecastEnsemble,
)

from app.pipeline.simulation.parity import (
    require_parity,
)


KEYS = [
    *FORECAST_KEYS,
    "Model",
]


class FrozenEnsemble:

    def __init__(
        self,
        weights,
        minimum_available_models=2,
    ):

        self.engine = ForecastEnsemble(
            weights=weights,

            minimum_available_models=(
                minimum_available_models
            ),
        )

    @staticmethod
    def align(
        reference,
        candidate,
    ):

        validate_predictions(reference)
        validate_predictions(candidate)

        expected = reference.sort_values(
            KEYS
        ).reset_index(drop=True)

        actual = candidate.sort_values(
            KEYS
        ).reset_index(drop=True)

        pd.testing.assert_frame_equal(

            expected[KEYS],

            actual[KEYS],

            check_dtype=False,
        )

        if not np.array_equal(

            expected["Prediction"]
            .isna().to_numpy(),

            actual["Prediction"]
            .isna().to_numpy(),
        ):

            raise ValueError(
                "Frozen constituent availability changed"
            )

        return expected, actual

    def reconstruct(
        self,
        reference_candidates,
        scenario_candidates,
    ):

        reference, scenario = self.align(
            reference_candidates,

            scenario_candidates,
        )

        original_ensemble = reference.loc[
            reference["Model"].eq("ensemble")
        ].copy()

        if original_ensemble.empty:

            raise ValueError(
                "Reference ensemble missing"
            )

        original_members = reference.loc[
            reference["Model"].ne("ensemble")
        ].copy()

        scenario_members = scenario.loc[
            scenario["Model"].ne("ensemble")
        ].copy()

        baseline = self.engine.predict(
            original_members
        )

        parity = require_parity(

            original_ensemble,

            baseline,
        )

        updated = self.engine.predict(
            scenario_members
        )

        aligned = baseline.merge(

            updated,

            on=KEYS,

            suffixes=(
                "_baseline",
                "_scenario",
            ),

            validate="one_to_one",
        )

        if not aligned[
            "Contributing_Models_baseline"
        ].eq(
            aligned[
                "Contributing_Models_scenario"
            ]
        ).all():

            raise ValueError(
                "Ensemble membership changed"
            )

        if not aligned[
            "Prediction_baseline"
        ].isna().eq(
            aligned[
                "Prediction_scenario"
            ].isna()
        ).all():

            raise ValueError(
                "Ensemble availability changed"
            )

        return updated, parity


def ensemble_configuration(config):

    return config.get(
        "machine_learning", {}
    ).get(
        "ensemble",
        {
            "weights": {
                "seasonal_naive": 1,
                "lightgbm_tweedie": 1,
                "lightgbm_hurdle": 1,
            },

            "minimum_available_models": 2,
        },
    )
