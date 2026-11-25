
import re
from collections import Counter
from typing import Any

import numpy as np
import pandas as pd


NULL_MARKERS = {
    "",
    "na",
    "n/a",
    "null",
    "none",
    "nan",
    "missing",
}

DATE_PATTERNS = {
    "YYYY-MM": r"^\d{4}-\d{2}$",
    "YYYY/MM": r"^\d{4}/\d{2}$",
    "YYYY-MM-DD": r"^\d{4}-\d{2}-\d{2}$",
    "DD/MM/YYYY_OR_MM/DD/YYYY":
        r"^\d{1,2}/\d{1,2}/\d{4}$",
    "MMM-YY": r"^[A-Za-z]{3}-\d{2}$",
    "MM/YYYY": r"^\d{1,2}/\d{4}$",
}


def percentage(
    count: int,
    total: int,
) -> float:

    return round(
        100 * count / total, 4
    ) if total else 0.0


class DataProfiler:

    def __init__(
        self,
        top_values: int = 20,
        sample_rows: int = 3,
    ):
        self.top_values = top_values
        self.sample_rows = sample_rows

    @staticmethod
    def missing_mask(
        series: pd.Series,
    ) -> pd.Series:

        normalized = (
            series.astype("string")
            .str.strip()
            .str.casefold()
        )

        return (
            series.isna()
            | normalized.isin(NULL_MARKERS)
        )

    @staticmethod
    def infer_type(
        valid: pd.Series,
    ) -> str:

        if valid.empty:
            return "empty"

        normalized = (
            valid.astype("string")
            .str.strip()
        )

        numeric = pd.to_numeric(
            normalized,
            errors="coerce",
        )

        finite = numeric[
            numeric.notna()
            & np.isfinite(numeric)
        ]

        ratio = len(finite) / len(valid)

        if ratio == 1:

            if ((finite % 1) == 0).all():
                return "integer"

            return "float"

        if ratio >= 0.8:
            return "mixed_numeric"

        return "text"

    @staticmethod
    def date_formats(
        series: pd.Series,
    ) -> dict[str, int]:

        counts = Counter()

        for value, count in series.value_counts().items():

            value = str(value).strip()

            for name, pattern in DATE_PATTERNS.items():

                if re.fullmatch(pattern, value):
                    counts[name] += int(count)
                    break

            else:
                counts["unknown_format"] += int(count)

        return dict(counts)

    @staticmethod
    def numeric_statistics(
        series: pd.Series,
    ) -> dict[str, Any] | None:

        numeric = pd.to_numeric(
            series,
            errors="coerce",
        )

        numeric = numeric[
            numeric.notna()
            & np.isfinite(numeric)
        ].astype(float)

        if numeric.empty:
            return None

        return {
            "count": int(len(numeric)),
            "min": float(numeric.min()),
            "max": float(numeric.max()),
            "mean": float(numeric.mean()),
            "median": float(numeric.median()),
            "std": float(
                numeric.std(ddof=0)
            ),
            "q01": float(numeric.quantile(0.01)),
            "q25": float(numeric.quantile(0.25)),
            "q75": float(numeric.quantile(0.75)),
            "q99": float(numeric.quantile(0.99)),
            "zero_count": int((numeric == 0).sum()),
            "negative_count": int(
                (numeric < 0).sum()
            ),
        }

    def profile_column(
        self,
        series: pd.Series,
    ) -> dict[str, Any]:

        total = len(series)

        missing = self.missing_mask(series)
        valid = series[~missing]

        blank_count = int(
            series.astype("string")
            .str.strip()
            .eq("")
            .sum()
        )

        missing_count = int(missing.sum())
        inferred = self.infer_type(valid)

        result = {
            "name": str(series.name),
            "raw_dtype": str(series.dtype),
            "inferred_dtype": inferred,
            "missing_count": missing_count,
            "missing_pct": percentage(
                missing_count, total
            ),
            "blank_count": blank_count,
            "distinct_count": int(valid.nunique()),
            "top_values": [
                {
                    "value": str(value),
                    "count": int(count),
                }
                for value, count
                in valid.value_counts()
                .head(self.top_values)
                .items()
            ],
        }

        if inferred in {
            "integer",
            "float",
            "mixed_numeric",
        }:

            result["numeric_statistics"] = (
                self.numeric_statistics(valid)
            )

        if re.search(
            r"date|timestamp",
            str(series.name),
            flags=re.IGNORECASE,
        ):

            result["date_formats"] = (
                self.date_formats(valid)
            )

        return result

    def profile(
        self,
        dataframe: pd.DataFrame,
        filename: str,
        primary_key: tuple[str, ...] = (),
    ) -> dict[str, Any]:

        rows, columns = dataframe.shape

        column_profiles = [
            self.profile_column(dataframe[column])
            for column in dataframe.columns
        ]

        missing_cells = sum(
            column["missing_count"]
            for column in column_profiles
        )

        exact_duplicates = int(
            dataframe.duplicated().sum()
        )

        key_duplicates = None

        if primary_key and all(
            column in dataframe.columns
            for column in primary_key
        ):

            key_duplicates = int(
                dataframe.duplicated(
                    subset=list(primary_key),
                    keep="first",
                ).sum()
            )

        samples = (
            dataframe.head(self.sample_rows)
            .astype(object)
        )

        samples = samples.where(
            samples.notna(),
            None,
        )

        return {
            "filename": filename,
            "rows": int(rows),
            "columns": int(columns),
            "column_names": list(dataframe.columns),
            "memory_bytes": int(
                dataframe.memory_usage(
                    deep=True
                ).sum()
            ),
            "missing_cells": int(missing_cells),
            "missing_pct": percentage(
                missing_cells,
                rows * columns,
            ),
            "exact_duplicate_rows": exact_duplicates,
            "primary_key": list(primary_key),
            "duplicate_key_rows": key_duplicates,
            "column_profiles": column_profiles,
            "sample_rows": samples.to_dict(
                orient="records"
            ),
        }
