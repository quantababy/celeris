
import numpy as np
import pandas as pd


class CalendarFeatures:

    def transform(
        self,
        dataframe: pd.DataFrame,
        date_column: str = "Date",
        prefix: str = "calendar_",
    ) -> pd.DataFrame:

        result = dataframe.copy(deep=True)

        dates = pd.to_datetime(
            result[date_column],
            errors="raise",
        )

        if dates.isna().any():

            raise ValueError(
                "Calendar features require valid dates"
            )

        month = dates.dt.month
        quarter = dates.dt.quarter

        result[f"{prefix}year"] = (
            dates.dt.year
        )

        result[f"{prefix}month"] = month

        result[f"{prefix}quarter"] = quarter

        result[f"{prefix}month_index"] = (
            dates.dt.year * 12 + month - 1
        )

        result[f"{prefix}month_sin"] = np.sin(
            2 * np.pi * (month - 1) / 12
        )

        result[f"{prefix}month_cos"] = np.cos(
            2 * np.pi * (month - 1) / 12
        )

        result[f"{prefix}quarter_sin"] = np.sin(
            2 * np.pi * (quarter - 1) / 4
        )

        result[f"{prefix}quarter_cos"] = np.cos(
            2 * np.pi * (quarter - 1) / 4
        )

        result[f"{prefix}days_in_month"] = (
            dates.dt.days_in_month
        )

        result[f"{prefix}is_quarter_start"] = (
            month.isin([1, 4, 7, 10])
            .astype("int8")
        )

        result[f"{prefix}is_quarter_end"] = (
            month.isin([3, 6, 9, 12])
            .astype("int8")
        )

        result[f"{prefix}is_year_start"] = (
            month.eq(1).astype("int8")
        )

        result[f"{prefix}is_year_end"] = (
            month.eq(12).astype("int8")
        )

        result[f"{prefix}is_first_half"] = (
            month.le(6).astype("int8")
        )

        return result
