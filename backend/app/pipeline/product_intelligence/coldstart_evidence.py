
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    prepare_forecast_keys,
    validate_predictions,
)

from app.pipeline.product_intelligence.contracts import (
    require_columns,
    numeric_column,
    nullable_sum,
    complete_sum,
)


class ColdStartEvidence:

    def __init__(
        self,
        minimum_history_months=6,
        minimum_peer_coverage=0.75,
        include_candidate_evidence=True,
        allow_unverified_confidence_scores=False,
    ):

        if minimum_history_months < 1:

            raise ValueError(
                "Invalid cold-start history threshold"
            )

        if not 0 < minimum_peer_coverage <= 1:

            raise ValueError(
                "Invalid peer coverage threshold"
            )

        if allow_unverified_confidence_scores:

            raise ValueError(
                "Unsupported confidence scoring"
            )

        self.minimum_history = (
            minimum_history_months
        )

        self.minimum_peer_coverage = (
            minimum_peer_coverage
        )

        self.include_candidates = (
            include_candidate_evidence
        )

    @staticmethod
    def number(value):

        if pd.isna(value):

            return None

        number = float(value)

        if not np.isfinite(number):

            raise ValueError(
                "Invalid cold-start evidence value"
            )

        return number

    @staticmethod
    def constant(
        frame,
        column,
    ):

        if column not in frame:

            return None

        values = frame[column]

        if values.isna().all():

            return None

        if (

            values.isna().any()

            or values.nunique() != 1
        ):

            raise ValueError(

                f"Origin evidence varies across "
                f"forecast horizons: {column}"
            )

        return values.iloc[0]

    def peer_evidence(
        self,
        frame,
        level,
    ):

        prefix = f"hierarchy_{level}"

        coverage = self.number(

            self.constant(
                frame,
                f"{prefix}_coverage",
            )
        )

        mean = self.number(

            self.constant(
                frame,
                f"{prefix}_peer_mean",
            )
        )

        count = self.number(

            self.constant(
                frame,
                f"{prefix}_peer_count",
            )
        )

        if coverage is not None and not 0 <= coverage <= 1:

            raise ValueError(
                "Invalid peer coverage"
            )

        if mean is not None and mean < 0:

            raise ValueError(
                "Negative peer demand"
            )

        if count is not None and (

            count < 0

            or not count.is_integer()
        ):

            raise ValueError(
                "Invalid peer count"
            )

        return {

            "coverage": coverage,

            "peer_mean": mean,

            "peer_count": count,

            "available": bool(

                coverage is not None

                and coverage >= (
                    self.minimum_peer_coverage
                )

                and mean is not None
            ),
        }

    def run(
        self,
        inference,
        forecasts,
        candidates=None,
    ):

        features = prepare_forecast_keys(
            inference
        )

        forecast = prepare_forecast_keys(
            forecasts
        )

        require_columns(

            features,

            {"rolling_12_count"},
        )

        require_columns(

            forecast,

            {
                "Point_Forecast",
                "Selected_Model",
            },
        )

        if features.empty or forecast.empty:

            raise ValueError(
                "Cold-start evidence inputs are empty"
            )

        if features["Origin"].nunique() != 1:

            raise ValueError(
                "Expected one inference origin"
            )

        features["rolling_12_count"] = (
            numeric_column(
                features,
                "rolling_12_count",
            )
        )

        forecast["Point_Forecast"] = (
            numeric_column(
                forecast,
                "Point_Forecast",
            )
        )

        columns = FORECAST_KEYS + [

            "Point_Forecast",

            "Selected_Model",
        ]

        result = features.merge(

            forecast[columns],

            on=FORECAST_KEYS,

            how="outer",

            indicator=True,

            validate="one_to_one",
        )

        if not result["_merge"].eq("both").all():

            raise ValueError(
                "Cold-start forecast key mismatch"
            )

        result = result.drop(
            columns="_merge"
        )

        result["coldstart_candidate"] = np.nan

        result["coldstart_candidate_method"] = pd.NA

        if self.include_candidates and candidates is not None:

            validate_predictions(candidates)

            cold = candidates.loc[

                candidates["Model"].eq("coldstart"),

                FORECAST_KEYS + [
                    "Prediction",
                    "Method",
                ],
            ].copy()

            cold = prepare_forecast_keys(
                cold
            )

            reference = result[
                FORECAST_KEYS
            ]

            check = cold.merge(

                reference,

                on=FORECAST_KEYS,

                how="left",

                indicator=True,
            )

            if not check["_merge"].eq("both").all():

                raise ValueError(
                    "Unknown cold-start candidate keys"
                )

            result = result.drop(

                columns=[

                    "coldstart_candidate",

                    "coldstart_candidate_method",
                ]
            ).merge(

                cold.rename(
                    columns={

                        "Prediction":
                            "coldstart_candidate",

                        "Method":
                            "coldstart_candidate_method",
                    }
                ),

                on=FORECAST_KEYS,

                how="left",

                validate="one_to_one",
            )

        records = []

        for key, group in result.groupby(

            ["SKU_ID", "Region"],

            sort=True,
        ):

            history_count = self.number(

                self.constant(

                    group,

                    "rolling_12_count",
                )
            )

            if history_count is not None and (

                history_count > 12

                or not history_count.is_integer()
            ):

                raise ValueError(
                    "Invalid historical observation count"
                )

            predecessor = self.constant(

                group,

                "Predecessor_SKU",
            )

            predecessor_mean = self.number(

                self.constant(

                    group,

                    "predecessor_rolling_6_mean",
                )
            )

            if predecessor_mean is not None and predecessor_mean < 0:

                raise ValueError(
                    "Negative predecessor demand"
                )

            predecessor_available = bool(

                predecessor is not None

                and predecessor != key[0]

                and predecessor_mean is not None
            )

            family_region = self.peer_evidence(

                group,

                "family_region",
            )

            family = self.peer_evidence(

                group,

                "family",
            )

            if history_count is None:

                status = "unknown_history"

            elif history_count >= self.minimum_history:

                status = "sufficient_history"

            elif predecessor_available:

                status = "predecessor_supported"

            elif (

                family_region["available"]

                or family["available"]
            ):

                status = "peer_supported"

            else:

                status = "insufficient_evidence"

            selected = group[
                "Selected_Model"
            ].astype("string")

            candidate = group[
                "coldstart_candidate"
            ]

            methods = sorted({

                str(value)

                for value in group.loc[

                    candidate.notna(),

                    "coldstart_candidate_method",
                ].dropna()
            })

            records.append({

                "SKU_ID": key[0],

                "Region": key[1],

                "origin":

                    str(
                        group["Origin"]
                        .iloc[0]
                        .date()
                    ),

                "history_observations_12m":
                    history_count,

                "coldstart_status":
                    status,

                "Predecessor_SKU":
                    predecessor,

                "predecessor_mean_units":
                    predecessor_mean,

                "predecessor_available":
                    predecessor_available,

                "family_region_peer_count":
                    family_region["peer_count"],

                "family_region_peer_coverage":
                    family_region["coverage"],

                "family_region_peer_mean":
                    family_region["peer_mean"],

                "family_peer_count":
                    family["peer_count"],

                "family_peer_coverage":
                    family["coverage"],

                "family_peer_mean":
                    family["peer_mean"],

                "forecast_rows":
                    len(group),

                "coldstart_candidate_rows":

                    int(
                        candidate.notna().sum()
                    ),

                "coldstart_candidate_methods":
                    "|".join(methods),

                "coldstart_selected_rows":

                    int(
                        selected.eq("coldstart")
                        .sum()
                    ),

                "known_final_forecast_units":

                    nullable_sum(
                        group["Point_Forecast"]
                    ),

                "complete_final_forecast_units":

                    complete_sum(
                        group["Point_Forecast"]
                    ),

                "confidence_score":
                    None,

                "review_required":

                    status in {

                        "unknown_history",

                        "insufficient_evidence",
                    },

                "production_ready":
                    False,
            })

        frame = pd.DataFrame(records)

        summary = {

            "represented_series":
                len(frame),

            "coldstart_status_counts": {

                str(key): int(value)

                for key, value in (

                    frame["coldstart_status"]

                    .value_counts()

                    .items()
                )
            },

            "coldstart_selected_rows":

                int(
                    frame["coldstart_selected_rows"]
                    .sum()
                ),

            "review_series":

                int(
                    frame["review_required"].sum()
                ),

            "confidence_calibrated":
                False,

            "production_ready":
                False,
        }

        return {

            "summary": summary,

            "items": frame,
        }
