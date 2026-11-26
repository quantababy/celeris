
import pandas as pd


class DriverSelector:

    def __init__(
        self,
        maximum_drivers=3,
        alpha=0.05,
        minimum_absolute_correlation=0.30,
    ):

        if maximum_drivers < 1:

            raise ValueError(
                "Maximum drivers must be positive"
            )

        if not 0 < alpha <= 1:

            raise ValueError(
                "Invalid significance threshold"
            )

        if not (
            0 <= minimum_absolute_correlation <= 1
        ):

            raise ValueError(
                "Invalid correlation threshold"
            )

        self.maximum_drivers = maximum_drivers
        self.alpha = alpha

        self.minimum_correlation = (
            minimum_absolute_correlation
        )

    def select(
        self,
        report: pd.DataFrame,
    ) -> pd.DataFrame:

        if report.empty:

            result = report.copy()

            result["Selection_Rank"] = (
                pd.Series(dtype="int64")
            )

            return result

        if report["Origin"].nunique() != 1:

            raise ValueError(
                "Select drivers independently per origin"
            )

        eligible = report.loc[
            report["Adjusted_P_Value"].le(
                self.alpha
            )

            & report[
                "Absolute_Correlation"
            ].ge(
                self.minimum_correlation
            )

            & report["Correlation"].notna()

        ].copy()

        eligible = eligible.sort_values(
            [
                "Absolute_Correlation",
                "Adjusted_P_Value",
                "Pairs",
                "Lag",
                "Indicator",
            ],

            ascending=[
                False,
                True,
                False,
                True,
                True,
            ],
        )

        # Keep only the strongest eligible lag
        # for each economic indicator.
        eligible = eligible.drop_duplicates(
            "Indicator",
            keep="first",
        )

        selected = eligible.head(
            self.maximum_drivers
        ).reset_index(drop=True)

        selected["Selection_Rank"] = (
            selected.index + 1
        )

        return selected
