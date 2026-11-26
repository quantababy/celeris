
from calendar import monthrange
from datetime import timedelta

import numpy as np
import pandas as pd


class LeadTimeDemand:

    REQUIRED = {
        "Target_Date",
        "SKU_ID",
        "Region",
        "Point_Forecast",
    }

    def __init__(self, forecasts):

        missing = (
            self.REQUIRED
            - set(forecasts.columns)
        )

        if missing:

            raise ValueError(
                f"Missing forecast columns: {sorted(missing)}"
            )

        frame = forecasts.copy()

        frame["Target_Date"] = pd.to_datetime(
            frame["Target_Date"],
            errors="raise",
        )

        dates = frame["Target_Date"]

        if dates.isna().any():

            raise ValueError(
                "Missing forecast month"
            )

        canonical = (
            dates.dt.to_period("M")
            .dt.to_timestamp()
        )

        if not dates.eq(canonical).all():

            raise ValueError(
                "Forecast dates must be month-start"
            )

        for column in [
            "SKU_ID",
            "Region",
        ]:

            frame[column] = (
                frame[column]
                .astype("string")
                .str.strip()
            )

            if (
                frame[column].isna().any()

                or frame[column].eq("").any()
            ):

                raise ValueError(
                    f"Invalid {column}"
                )

        keys = [
            "SKU_ID",
            "Region",
            "Target_Date",
        ]

        if frame.duplicated(keys).any():

            raise ValueError(
                "Duplicate monthly forecast keys"
            )

        frame["Point_Forecast"] = pd.to_numeric(
            frame["Point_Forecast"],
            errors="raise",
        )

        values = frame[
            "Point_Forecast"
        ].to_numpy(
            dtype=float,
            na_value=np.nan,
        )

        if (
            np.isinf(values).any()

            or (values < 0).any()
        ):

            raise ValueError(
                "Invalid forecast demand"
            )

        self.series = {

            key: group.set_index(
                "Target_Date"
            )["Point_Forecast"].sort_index()

            for key, group in frame.groupby(
                ["SKU_ID", "Region"],
                sort=False,
            )
        }

    def estimate(
        self,
        sku,
        region,
        start,
        days,
    ):

        if (
            not isinstance(days, int)

            or isinstance(days, bool)

            or days < 0
        ):

            raise ValueError(
                "Invalid demand coverage period"
            )

        start = pd.Timestamp(start).normalize()

        if pd.isna(start):

            raise ValueError(
                "Missing planning date"
            )

        end = start + timedelta(days=days)

        history = self.series.get(
            (sku, region)
        )

        cursor = start

        known_days = 0

        known_units = 0.0

        segments = []

        while cursor < end:

            month = cursor.to_period(
                "M"
            ).to_timestamp()

            next_month = month + (
                pd.offsets.MonthBegin(1)
            )

            stop = min(
                end,
                next_month,
            )

            covered_days = (
                stop - cursor
            ).days

            calendar_days = monthrange(
                month.year,
                month.month,
            )[1]

            value = (
                history.get(month, np.nan)

                if history is not None

                else np.nan
            )

            available = pd.notna(value)

            units = (

                float(value)
                * covered_days
                / calendar_days

                if available

                else None
            )

            if available:

                known_units += units

                known_days += covered_days

            segments.append({

                "month": str(month.date()),

                "start": str(cursor.date()),

                "end_exclusive": str(stop.date()),

                "calendar_days": calendar_days,

                "covered_days": covered_days,

                "monthly_forecast": (
                    float(value)
                    if available
                    else None
                ),

                "allocated_units": units,

                "available": bool(available),
            })

            cursor = stop

        complete = known_days == days

        return {

            "start": str(start.date()),

            "end_exclusive": str(end.date()),

            "requested_days": days,

            "known_days": known_days,

            "unknown_days": days - known_days,

            "coverage": (
                known_days / days
                if days
                else 1.0
            ),

            "complete": complete,

            "known_demand_units": known_units,

            "demand_units": (
                known_units

                if complete

                else None
            ),

            "allocation_method":
                "uniform_calendar_days",

            "segments": segments,
        }
