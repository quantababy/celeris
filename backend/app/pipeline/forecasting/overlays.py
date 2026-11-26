
import numpy as np
import pandas as pd

from app.pipeline.forecasting.validation import (
    validate_probabilistic,
)


VALUE_COLUMNS = [
    "Point_Forecast",
    "P10",
    "P50",
    "P90",
]


class EventOverlayEngine:

    def __init__(
        self,
        contracts_confirmed=False,
        allow_reviewed_overlays=False,
        minimum_multiplier=0.25,
        maximum_multiplier=3.0,
    ):

        if not (
            0 < minimum_multiplier
            <= 1
            <= maximum_multiplier
        ):

            raise ValueError(
                "Invalid event multiplier bounds"
            )

        self.confirmed = contracts_confirmed

        self.enabled = (
            allow_reviewed_overlays
        )

        self.minimum = minimum_multiplier

        self.maximum = maximum_multiplier

    def apply(
        self,
        forecasts,
        overlays=None,
    ):

        validate_probabilistic(
            forecasts
        )

        result = forecasts.copy()

        result["Event_Multiplier"] = 1.0

        result["Applied_Event_ID"] = pd.Series(
            pd.NA,
            index=result.index,
            dtype="string",
        )

        result["Event_Overlay_Status"] = (
            "not_applied"
        )

        if not (
            self.confirmed and self.enabled
        ):

            result["Event_Overlay_Status"] = (
                "disabled_or_unverified"
            )

            return result

        if overlays is None or overlays.empty:

            return result

        required = [
            "Event_ID",
            "SKU_ID",
            "Region",
            "Start_Date",
            "End_Date",
            "Available_Date",
            "Multiplier",
            "Approved",
            "Already_In_Model",
        ]

        events = overlays[
            required
        ].copy()

        if (
            events["Event_ID"].isna().any()

            or events["Event_ID"].duplicated().any()
        ):

            raise ValueError(
                "Invalid event identifiers"
            )

        for column in [
            "Start_Date",
            "End_Date",
            "Available_Date",
        ]:

            events[column] = pd.to_datetime(
                events[column],
                errors="raise",
            ).dt.to_period(
                "M"
            ).dt.to_timestamp()

        if (
            events[
                [
                    "Start_Date",
                    "End_Date",
                    "Available_Date",
                ]
            ].isna().any().any()

            or events["Start_Date"].gt(
                events["End_Date"]
            ).any()
        ):

            raise ValueError(
                "Invalid event date range"
            )

        for column in [
            "Approved",
            "Already_In_Model",
        ]:

            if not events[column].isin(
                [True, False]
            ).all():

                raise ValueError(
                    f"Invalid event flag: {column}"
                )

        events["Multiplier"] = pd.to_numeric(
            events["Multiplier"],
            errors="raise",
        )

        if (
            not np.isfinite(
                events["Multiplier"]
            ).all()

            or not events["Multiplier"].between(
                self.minimum,
                self.maximum,
            ).all()
        ):

            raise ValueError(
                "Event multiplier outside bounds"
            )

        events = events.loc[
            events["Approved"].eq(True)

            & events[
                "Already_In_Model"
            ].eq(False)
        ]

        origin = pd.to_datetime(
            result["Origin"]
        )

        target = pd.to_datetime(
            result["Target_Date"]
        )

        for event in events.itertuples(
            index=False
        ):

            match = (

                result["SKU_ID"].eq(
                    event.SKU_ID
                )

                & result["Region"].eq(
                    event.Region
                )

                & origin.ge(
                    event.Available_Date
                )

                & target.between(
                    event.Start_Date,
                    event.End_Date,
                )
            )

            if "Lifecycle_Fixed_Zero" in result:

                match &= ~result[
                    "Lifecycle_Fixed_Zero"
                ]

            if result.loc[
                match,
                "Applied_Event_ID",
            ].notna().any():

                raise ValueError(
                    "Overlapping approved event overlays"
                )

            result.loc[
                match,
                VALUE_COLUMNS,
            ] *= float(
                event.Multiplier
            )

            result.loc[
                match,
                "Event_Multiplier",
            ] = float(
                event.Multiplier
            )

            result.loc[
                match,
                "Applied_Event_ID",
            ] = str(
                event.Event_ID
            )

            result.loc[
                match,
                "Event_Overlay_Status",
            ] = "reviewed_overlay"

        if "Zero_Probability" in result:

            adjusted = result[
                "Applied_Event_ID"
            ].notna()

            # The old probability model may no
            # longer describe the adjusted demand.

            result.loc[
                adjusted,
                "Zero_Probability",
            ] = np.nan

        validate_probabilistic(result)

        return result
