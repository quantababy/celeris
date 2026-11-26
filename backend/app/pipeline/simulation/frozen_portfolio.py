
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    validate_predictions,
)

from app.pipeline.simulation.rescoring import (
    FrozenRescorer,
)

from app.pipeline.simulation.parity import (
    require_parity,
)

from app.pipeline.simulation.frozen_ensemble import (
    FrozenEnsemble,
    ensemble_configuration,
)

from app.pipeline.simulation.macro_engine import (
    apply_frozen_policy,
)


KEYS = [
    *FORECAST_KEYS,
    "Model",
]

ML_MODELS = {
    "lightgbm_tweedie",
    "lightgbm_hurdle",
    "coldstart",
}


class FrozenPortfolio:

    def __init__(
        self,
        engine,
        mutable_features,
    ):

        if not engine.fitted:

            raise RuntimeError(
                "Frozen fitted engine required"
            )

        self.engine = engine

        self.rescorer = FrozenRescorer(

            predict=engine.predict,

            supported_models=ML_MODELS,

            mutable_features=(
                mutable_features
            ),
        )

        self.ensemble = FrozenEnsemble(

            **ensemble_configuration(
                engine.config
            )
        )

    def candidates(
        self,
        baseline_features,
        scenario_features,
        reference_candidates,
    ):

        validate_predictions(
            reference_candidates
        )

        rescored = self.rescorer.run(

            baseline_features,

            scenario_features,

            reference_candidates,
        )

        updated_ml = rescored[
            "predictions"
        ][KEYS + ["Prediction"]].rename(

            columns={
                "Prediction":
                    "_scenario_prediction",
            },
        )

        updated = reference_candidates.merge(

            updated_ml,

            on=KEYS,

            how="left",

            validate="one_to_one",
        )

        ml_mask = updated[
            "Model"
        ].isin(ML_MODELS)

        reference_availability = updated.loc[
            ml_mask,
            "Prediction",
        ].isna()

        scenario_availability = updated.loc[
            ml_mask,
            "_scenario_prediction",
        ].isna()

        if not reference_availability.eq(
            scenario_availability
        ).all():

            raise ValueError(
                "Frozen ML availability changed"
            )

        updated.loc[
            ml_mask,

            "Prediction",

        ] = updated.loc[
            ml_mask,

            "_scenario_prediction",
        ]

        updated = updated.drop(
            columns="_scenario_prediction"
        )

        # Cold-start predictions must not depend
        # on altered macroeconomic features.

        require_parity(

            reference_candidates.loc[
                reference_candidates["Model"].eq(
                    "coldstart"
                )
            ],

            updated.loc[
                updated["Model"].eq(
                    "coldstart"
                )
            ],
        ) if reference_candidates.loc[
            reference_candidates["Model"].eq(
                "coldstart"
            ),
            "Prediction",
        ].notna().any() else None

        ensemble, parity = (
            self.ensemble.reconstruct(

                reference_candidates,

                updated,
            )
        )

        updated = updated.merge(

            ensemble[
                KEYS + ["Prediction"]
            ].rename(

                columns={
                    "Prediction":
                        "_ensemble_prediction"
                }
            ),

            on=KEYS,

            how="left",

            validate="one_to_one",
        )

        ensemble_mask = updated[
            "Model"
        ].eq("ensemble")

        updated.loc[
            ensemble_mask,

            "Prediction",

        ] = updated.loc[
            ensemble_mask,

            "_ensemble_prediction",
        ]

        updated = updated.drop(
            columns="_ensemble_prediction"
        )

        validate_predictions(updated)

        comparison = reference_candidates[
            KEYS + ["Prediction"]
        ].merge(

            updated[
                KEYS + ["Prediction"]
            ],

            on=KEYS,

            suffixes=(
                "_baseline",
                "_scenario",
            ),

            validate="one_to_one",
        )

        comparison["Delta_Units"] = (

            comparison["Prediction_scenario"]

            - comparison["Prediction_baseline"]
        )

        return {
            "candidates": updated,

            "comparison": comparison,

            "ml_parity":
                rescored["parity"],

            "ensemble_parity":
                parity,

            "changed_features":
                rescored["changed_features"],
        }

    def run(
        self,
        baseline_features,
        scenario_features,
        reference_candidates,
        final_forecasts,
    ):

        output = self.candidates(

            baseline_features,

            scenario_features,

            reference_candidates,
        )

        baseline = final_forecasts.copy(
            deep=True
        )

        if "Event_Multiplier" not in baseline:

            raise ValueError(
                "Event multiplier metadata required"
            )

        multipliers = pd.to_numeric(

            baseline["Event_Multiplier"],

            errors="raise",
        ).to_numpy(dtype=float)

        if (
            not np.isfinite(
                multipliers
            ).all()

            or (multipliers < 0).any()
        ):

            raise ValueError(
                "Invalid baseline event multiplier"
            )

        adjusted = output[
            "comparison"
        ].merge(

            baseline[
                FORECAST_KEYS
                + ["Event_Multiplier"]
            ],

            on=FORECAST_KEYS,

            how="left",

            validate="many_to_one",
        )

        if adjusted[
            "Event_Multiplier"
        ].isna().any():

            raise ValueError(
                "Forecast event alignment failed"
            )

        # Preserve the existing multiplicative
        # event transformation on model response.

        adjusted["Delta_Units"] *= (
            adjusted["Event_Multiplier"]
        )

        impact = apply_frozen_policy(

            baseline,

            adjusted,
        )

        values = impact[
            "records"
        ]["Scenario_Units"].to_numpy(

            dtype=float,

            na_value=np.nan,
        )

        if (
            np.isinf(values).any()

            or (values < 0).any()
        ):

            raise ValueError(
                "Invalid frozen scenario forecast"
            )

        if not output[
            "changed_features"
        ]:

            expected = impact["records"][
                "Baseline_Units"
            ].to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            if not np.allclose(

                expected,

                values,

                atol=1e-6,

                rtol=1e-7,

                equal_nan=True,
            ):

                raise ValueError(
                    "Final zero-shock parity failed"
                )

        return {
            **impact,

            "candidates":
                output["candidates"],

            "candidate_comparison":
                output["comparison"],

            "ml_parity":
                output["ml_parity"],

            "ensemble_parity":
                output["ensemble_parity"],

            "changed_features":
                output["changed_features"],

            "method":
                "frozen_model_delta",

            "production_ready":
                False,
        }
