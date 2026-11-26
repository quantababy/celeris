
import numpy as np
import pandas as pd


METHODS = (
    "level",
    "diff_1",
    "diff_12",
    "pct_1",
    "pct_12",
)


def transform_series(
    series: pd.Series,
    method: str,
) -> pd.Series:

    values = pd.to_numeric(
        series,
        errors="coerce",
    ).astype(float)

    values = values.where(
        np.isfinite(values)
    )

    if method == "level":

        result = values

    elif method == "diff_1":

        result = values.diff(1)

    elif method == "diff_12":

        result = values.diff(12)

    elif method in {"pct_1", "pct_12"}:

        lag = (
            1 if method == "pct_1"
            else 12
        )

        previous = values.shift(lag)

        result = (
            values
            / previous.where(previous.ne(0))
            - 1
        )

    else:

        raise ValueError(
            f"Unknown transformation: {method}"
        )

    return result.where(
        np.isfinite(result)
    )


class MacroTransformer:

    def __init__(
        self,
        methods=METHODS,
    ):

        if not methods or not set(
            methods
        ).issubset(METHODS):

            raise ValueError(
                "Invalid macro transformations"
            )

        self.methods = tuple(
            dict.fromkeys(methods)
        )

    def transform(
        self,
        snapshot: pd.DataFrame,
        start=None,
        end=None,
    ) -> pd.DataFrame:

        if snapshot.duplicated(
            ["Date", "Indicator"]
        ).any():

            raise ValueError(
                "Multiple vintages remain in snapshot"
            )

        if snapshot.empty:

            return pd.DataFrame(
                index=pd.DatetimeIndex(
                    [],
                    name="Date",
                )
            )

        frame = snapshot.pivot(
            index="Date",
            columns="Indicator",
            values="Value",
        ).sort_index()

        first = (
            pd.Timestamp(start)
            if start is not None
            else frame.index.min()
        )

        last = (
            pd.Timestamp(end)
            if end is not None
            else frame.index.max()
        )

        first = first.to_period("M").to_timestamp()
        last = last.to_period("M").to_timestamp()

        if first > last:

            raise ValueError(
                "Invalid macroeconomic calendar"
            )

        calendar = pd.date_range(
            first,
            last,
            freq="MS",
            name="Date",
        )

        frame = frame.reindex(calendar)

        features = {}

        for indicator in sorted(frame.columns):

            for method in self.methods:

                name = (
                    f"{indicator}__{method}"
                )

                features[name] = transform_series(
                    frame[indicator],
                    method,
                )

        return pd.DataFrame(
            features,
            index=calendar,
        )
