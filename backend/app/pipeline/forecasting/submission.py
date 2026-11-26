
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd


SUBMISSION_KEYS = [
    "Date",
    "SKU_ID",
    "Region",
]

TARGET = "Units_Sold_Forecast"

SUBMISSION_COLUMNS = [
    *SUBMISSION_KEYS,
    TARGET,
]


def normalize_keys(frame):

    result = frame.copy()

    dates = pd.to_datetime(
        result["Date"],
        errors="raise",
    )

    if dates.isna().any():

        raise ValueError(
            "Missing submission dates"
        )

    canonical = dates.dt.to_period(
        "M"
    ).dt.to_timestamp()

    if not dates.eq(canonical).all():

        raise ValueError(
            "Submission dates must be month-start"
        )

    result["Date"] = canonical

    for column in [
        "SKU_ID",
        "Region",
    ]:

        values = (
            result[column]
            .astype("string")
        )

        if (
            values.isna().any()

            or values.str.strip().eq("").any()

            or not values.eq(
                values.str.strip()
            ).all()
        ):

            raise ValueError(
                f"Invalid submission key: {column}"
            )

        result[column] = values

    if result.duplicated(
        SUBMISSION_KEYS
    ).any():

        raise ValueError(
            "Duplicate submission keys"
        )

    return result


class SubmissionBuilder:

    def __init__(
        self,
        expected_rows=None,
        maximum_units=2147483647,
        rounding="half_up",
    ):

        if (
            expected_rows is not None

            and expected_rows < 1
        ):

            raise ValueError(
                "Invalid expected submission rows"
            )

        if not (
            1 <= maximum_units
            <= np.iinfo(np.int32).max
        ):

            raise ValueError(
                "Invalid submission unit limit"
            )

        if rounding != "half_up":

            raise ValueError(
                "Unsupported rounding method"
            )

        self.expected_rows = expected_rows

        self.maximum_units = maximum_units

    def build(
        self,
        test_keys,
        forecasts,
    ):

        requested = normalize_keys(
            test_keys[
                SUBMISSION_KEYS
            ]
        )

        if requested.empty:

            raise ValueError(
                "Empty submission request"
            )

        if (
            self.expected_rows is not None

            and len(requested)
            != self.expected_rows
        ):

            raise ValueError(
                "Unexpected test row count"
            )

        source = forecasts[
            [
                "Target_Date",
                "SKU_ID",
                "Region",
                "Point_Forecast",
            ]
        ].rename(
            columns={
                "Target_Date": "Date"
            }
        )

        source = normalize_keys(
            source
        )

        if len(source) != len(requested):

            raise ValueError(
                "Forecast and test row counts differ"
            )

        requested["_order"] = np.arange(
            len(requested)
        )

        merged = requested.merge(
            source,

            on=SUBMISSION_KEYS,

            how="outer",

            validate="one_to_one",

            indicator=True,
        )

        if not merged["_merge"].eq(
            "both"
        ).all():

            raise ValueError(
                "Forecast and test keys differ"
            )

        prediction = pd.to_numeric(
            merged["Point_Forecast"],
            errors="raise",
        ).to_numpy(
            dtype=float,
            na_value=np.nan,
        )

        if (
            not np.isfinite(prediction).all()

            or (prediction < 0).any()
        ):

            raise ValueError(
                "Missing or invalid submission forecast"
            )

        rounded = np.floor(
            prediction + 0.5
        )

        if (
            rounded > self.maximum_units
        ).any():

            raise ValueError(
                "Submission forecast exceeds unit limit"
            )

        merged[TARGET] = rounded.astype(
            np.int64
        )

        result = merged.sort_values(
            "_order",
            kind="stable",
        )[
            SUBMISSION_COLUMNS
        ].reset_index(drop=True)

        result["Date"] = result[
            "Date"
        ].dt.strftime(
            "%Y-%m-%d"
        )

        self.validate(
            result,
            test_keys,
        )

        return result

    def validate(
        self,
        submission,
        test_keys,
    ):

        if list(submission.columns) != (
            SUBMISSION_COLUMNS
        ):

            raise ValueError(
                "Invalid submission schema"
            )

        actual = normalize_keys(
            submission
        )

        expected = normalize_keys(
            test_keys[
                SUBMISSION_KEYS
            ]
        )

        if (
            self.expected_rows is not None

            and len(actual)
            != self.expected_rows
        ):

            raise ValueError(
                "Invalid submission row count"
            )

        pd.testing.assert_frame_equal(

            actual[
                SUBMISSION_KEYS
            ].reset_index(drop=True),

            expected[
                SUBMISSION_KEYS
            ].reset_index(drop=True),

            check_dtype=False,
        )

        values = pd.to_numeric(
            actual[TARGET],
            errors="raise",
        ).to_numpy(
            dtype=float,
            na_value=np.nan,
        )

        if (
            not np.isfinite(values).all()

            or (values < 0).any()

            or (values > self.maximum_units).any()

            or not np.equal(
                values,
                np.floor(values),
            ).all()
        ):

            raise ValueError(
                "Invalid submitted unit values"
            )

        return {
            "rows": len(actual),

            "duplicate_keys": 0,

            "missing_predictions": 0,

            "negative_predictions": 0,

            "fractional_predictions": 0,

            "total_forecast_units": int(
                values.sum()
            ),

            "valid": True,
        }

    def write(
        self,
        submission,
        test_keys,
        path,
    ):

        self.validate(
            submission,
            test_keys,
        )

        path = Path(path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary = path.with_name(
            f".{path.name}.{uuid4().hex}.tmp"
        )

        try:

            submission.to_csv(
                temporary,
                index=False,
                encoding="utf-8",
            )

            restored = pd.read_csv(
                temporary,

                dtype={
                    "SKU_ID": "string",
                    "Region": "string",
                    "Date": "string",
                },

                keep_default_na=False,
            )

            self.validate(
                restored,
                test_keys,
            )

            temporary.replace(path)

        finally:

            temporary.unlink(
                missing_ok=True
            )

        return path
