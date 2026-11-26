
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.drivers.availability import (
    MacroVintageStore,
    indicator_name,
    month_start,
)

from app.pipeline.drivers.macro import (
    MacroTransformer,
)

from app.pipeline.drivers.leadlag import (
    LeadLagAnalyzer,
    REPORT_COLUMNS,
)

from app.pipeline.drivers.selection import (
    DriverSelector,
)

from app.pipeline.drivers.projections import (
    TargetMacroAligner,
    lookup_value,
)


class MacroFeatureBuilder:

    def __init__(
        self,
        macro_data: pd.DataFrame,
        config=None,
        config_path=None,
    ):

        if config is None:

            path = Path(
                config_path
                or settings.BASE_DIR
                / "config"
                / "drivers.yaml"
            )

            with path.open(
                encoding="utf-8"
            ) as file:

                config = yaml.safe_load(file)

        self.config = config

        self.indicators = tuple(
            dict.fromkeys(
                indicator_name(name)
                for name in config.get(
                    "indicators", []
                )
            )
        )

        self.store = MacroVintageStore(
            macro_data,
            **config.get("availability", {}),
        )

        self.transformer = MacroTransformer(
            **config.get("transformations", {})
        )

        screening = config.get(
            "significance", {}
        )

        selection = config.get(
            "selection", {}
        )

        leadlag = config.get(
            "leadlag", {}
        )

        self.analyzer = LeadLagAnalyzer(
            **leadlag,

            correction_method=selection.get(
                "correction_method",
                "by",
            ),
        )

        self.selector = DriverSelector(
            maximum_drivers=selection.get(
                "maximum_drivers",
                3,
            ),

            alpha=screening.get(
                "alpha", 0.05
            ),

            minimum_absolute_correlation=(
                screening.get(
                    "minimum_absolute_correlation",
                    0.30,
                )
            ),
        )

        self.aligner = TargetMacroAligner(
            self.indicators,

            method=leadlag.get(
                "indicator_transform",
                "diff_1",
            ),
        )

        feature_config = config.get(
            "features", {}
        )

        self.lags = tuple(
            sorted(
                set(
                    feature_config.get(
                        "historical_lags",
                        [0, 1, 3, 6, 12],
                    )
                )
            )
        )

        if any(
            not isinstance(lag, int)
            or lag < 0
            for lag in self.lags
        ):

            raise ValueError(
                "Invalid macro historical lags"
            )

        self.include_target = (
            feature_config.get(
                "include_target_aligned",
                True,
            )
        )

        self.include_availability = (
            feature_config.get(
                "include_availability_indicators",
                True,
            )
        )

        if (
            self.include_target
            and self.aligner.method not in
            self.transformer.methods
        ):

            raise ValueError(
                "Target-aligned transformation "
                "must be enabled"
            )

    def historical_features(
        self,
        origin,
        transformed,
    ):

        result = {}

        for indicator in self.indicators:

            for method in self.transformer.methods:

                for lag in self.lags:

                    reference = (
                        origin
                        - pd.DateOffset(
                            months=lag
                        )
                    )

                    name = (
                        f"macro_{indicator}"
                        f"_{method}_lag_{lag}"
                    )

                    value = lookup_value(
                        transformed,
                        reference,
                        indicator,
                        method,
                    )

                    result[name] = value

                    if self.include_availability:

                        result[
                            f"{name}_available"
                        ] = int(
                            np.isfinite(value)
                        )

        return result

    def build(
        self,
        direct_features: pd.DataFrame,
        demand: pd.Series,
        demand_delay_months=0,
        scenario="baseline",
    ) -> tuple[pd.DataFrame, pd.DataFrame]:

        if direct_features.empty:

            raise ValueError(
                "Direct feature dataset is empty"
            )

        original = direct_features.copy()

        for column in (
            "Origin",
            "Target_Date",
        ):

            original[column] = pd.to_datetime(
                original[column],
                errors="raise",
            ).dt.to_period("M").dt.to_timestamp()

        if original[
            ["Origin", "Target_Date"]
        ].isna().any().any():

            raise ValueError(
                "Missing origin or target dates"
            )

        if original["Target_Date"].le(
            original["Origin"]
        ).any():

            raise ValueError(
                "Macro target must occur after origin"
            )

        if any(
            column.startswith("macro_")
            for column in original.columns
        ):

            raise ValueError(
                "Macro features already present"
            )

        pairs = original[
            ["Origin", "Target_Date"]
        ].drop_duplicates()

        feature_rows = []
        reports = []

        for origin, group in pairs.groupby(
            "Origin",
            sort=True,
        ):

            actual = self.store.snapshot(
                origin,
                include_projections=False,
            )

            actual = actual.loc[
                actual["Indicator"].isin(
                    self.indicators
                )
            ]

            historical = (
                self.transformer.transform(
                    actual
                )
            )

            history_features = (
                self.historical_features(
                    origin,
                    historical,
                )
            )

            report = self.analyzer.analyze(
                demand,
                actual,
                origin=origin,

                demand_delay_months=(
                    demand_delay_months
                ),
            )

            selected = self.selector.select(
                report
            )

            report = report.copy()

            selected_pairs = set(
                zip(
                    selected["Indicator"],
                    selected["Lag"],
                )
            )

            report["Selected"] = [
                (indicator, lag)
                in selected_pairs

                for indicator, lag in zip(
                    report["Indicator"],
                    report["Lag"],
                )
            ]

            reports.append(report)

            mixed = self.store.snapshot(
                origin,
                scenario=scenario,
                include_projections=True,
            )

            mixed = mixed.loc[
                mixed["Indicator"].isin(
                    self.indicators
                )
            ]

            transformed = (
                self.transformer.transform(
                    mixed
                )
            )

            for target in group[
                "Target_Date"
            ]:

                item = {
                    "Origin": origin,

                    "Target_Date": target,

                    **history_features,
                }

                if self.include_target:

                    item.update(
                        self.aligner.features(
                            target,
                            selected,
                            transformed,
                            mixed,
                        )
                    )

                feature_rows.append(item)

        macro_features = pd.DataFrame(
            feature_rows
        )

        result = original.merge(
            macro_features,
            on=["Origin", "Target_Date"],
            how="left",
            sort=False,
            validate="many_to_one",
        )

        if len(result) != len(original):

            raise AssertionError(
                "Macro merge changed forecast row count"
            )

        driver_report = (
            pd.concat(
                reports,
                ignore_index=True,
            )
            if reports
            else pd.DataFrame(
                columns=[
                    *REPORT_COLUMNS,
                    "Selected",
                ]
            )
        )

        return result, driver_report
