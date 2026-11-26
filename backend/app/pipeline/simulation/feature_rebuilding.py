
import numpy as np
import pandas as pd

from app.pipeline.drivers.availability import (
    MacroVintageStore,
    indicator_name,
)

from app.pipeline.drivers.macro import (
    MacroTransformer,
)

from app.pipeline.drivers.projections import (
    TargetMacroAligner,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    prepare_forecast_keys,
)

from app.pipeline.simulation.macro_shocks import (
    MacroShockEngine,
)


class FrozenMacroFeatures:

    def __init__(
        self,
        config,
        indicator_bounds=None,
    ):

        self.config = config

        availability = config.get(
            "availability", {}
        )

        if not availability.get(
            "contracts_confirmed", False
        ):

            raise ValueError(
                "Macro source contracts unconfirmed"
            )

        if not availability.get(
            "allow_projections", False
        ):

            raise ValueError(
                "Macro projections not authorized"
            )

        if not config.get(
            "features", {}
        ).get(
            "include_target_aligned", True
        ):

            raise ValueError(
                "Target macro features disabled"
            )

        self.indicators = tuple(
            dict.fromkeys(

                indicator_name(name)

                for name in config.get(
                    "indicators", []
                )
            )
        )

        if not self.indicators:

            raise ValueError(
                "No registered macro indicators"
            )

        self.transformer = MacroTransformer(
            **config.get(
                "transformations", {}
            )
        )

        self.aligner = TargetMacroAligner(

            self.indicators,

            method=config.get(
                "leadlag", {}
            ).get(
                "indicator_transform",
                "diff_1",
            ),
        )

        if (
            self.aligner.method
            not in self.transformer.methods
        ):

            raise ValueError(
                "Target transformation disabled"
            )

        self.shocks = MacroShockEngine(
            indicator_bounds=indicator_bounds,
        )

    @property
    def mutable_features(self):

        return {

            f"macro_{indicator}_target_{suffix}"

            for indicator in self.indicators

            for suffix in [
                "value",
                "available",
                "uses_projection",
            ]
        }

    def selected_drivers(
        self,
        baseline,
    ):

        records = []

        maximum_lag = self.config.get(
            "leadlag", {}
        ).get(
            "maximum_lag", 12
        )

        for indicator in self.indicators:

            prefix = (
                f"macro_{indicator}_target"
            )

            selected = baseline[
                f"{prefix}_selected"
            ]

            lead = baseline[
                f"{prefix}_lead"
            ]

            if (
                selected.isna().any()

                or not selected.isin(
                    [0, 1]
                ).all()

                or selected.nunique() != 1
            ):

                raise ValueError(
                    "Inconsistent frozen driver selection"
                )

            if selected.iloc[0] == 0:

                if lead.notna().any():

                    raise ValueError(
                        "Unselected driver has a lag"
                    )

                continue

            if (
                lead.isna().any()

                or lead.nunique() != 1
            ):

                raise ValueError(
                    "Inconsistent frozen driver lag"
                )

            lag = float(
                lead.iloc[0]
            )

            if (
                not np.isfinite(lag)

                or lag != int(lag)

                or not 0 <= lag <= maximum_lag
            ):

                raise ValueError(
                    "Invalid frozen macro lead"
                )

            records.append({
                "Indicator": indicator,
                "Lag": int(lag),
            })

        return pd.DataFrame(

            records,

            columns=[
                "Indicator",
                "Lag",
            ],
        )

    def rebuild(
        self,
        baseline,
        macro_data,
        origin,
        selected,
    ):

        store = MacroVintageStore(

            macro_data,

            contracts_confirmed=True,

            allow_projections=True,
        )

        snapshot = store.snapshot(

            origin,

            scenario="baseline",

            include_projections=True,
        )

        snapshot = snapshot.loc[
            snapshot["Indicator"].isin(
                self.indicators
            )
        ]

        transformed = (
            self.transformer.transform(
                snapshot
            )
        )

        rows = []

        for target in baseline[
            "Target_Date"
        ].drop_duplicates():

            rows.append({

                "Target_Date": target,

                **self.aligner.features(

                    target,

                    selected,

                    transformed,

                    snapshot,
                ),
            })

        updated = pd.DataFrame(rows)

        aligned = baseline[
            ["Target_Date"]
        ].merge(

            updated,

            on="Target_Date",

            how="left",

            sort=False,

            validate="many_to_one",
        )

        result = baseline.copy(
            deep=True
        )

        for column in updated.columns:

            if column == "Target_Date":
                continue

            if column not in baseline:

                raise ValueError(
                    f"Missing frozen feature: {column}"
                )

            result[column] = (
                aligned[column]
                .astype(baseline[column].dtype)
            )

        return result

    def run(
        self,
        baseline,
        macro_data,
        request,
    ):

        frame = prepare_forecast_keys(
            baseline
        ).sort_values(
            FORECAST_KEYS
        ).reset_index(drop=True)

        if frame.empty:

            raise ValueError(
                "Empty frozen inference features"
            )

        origin = pd.Timestamp(
            request.origin
        )

        if not frame["Origin"].eq(
            origin
        ).all():

            raise ValueError(
                "Macro scenario origin mismatch"
            )

        if (
            self.mutable_features
            - set(frame.columns)
        ):

            raise ValueError(
                "Target macro feature schema incomplete"
            )

        selected = self.selected_drivers(
            frame
        )

        selected_names = set(
            selected["Indicator"]
        )

        normalized_shocks = tuple(

            shock.model_copy(
                update={
                    "indicator": indicator_name(
                        shock.indicator
                    )
                }
            )

            for shock in request.shocks
        )

        normalized = request.model_copy(
            update={
                "shocks": normalized_shocks
            }
        )

        for shock in normalized.shocks:

            if shock.indicator not in selected_names:

                raise ValueError(
                    "Indicator not selected by "
                    "the original forecasting run"
                )

            if pd.Timestamp(shock.end) > (
                frame["Target_Date"].max()
            ):

                raise ValueError(
                    "Macro shock outside forecast window"
                )

        macro = MacroVintageStore.prepare(
            macro_data
        )

        rebuilt_baseline = self.rebuild(

            frame,

            macro,

            origin,

            selected,
        )

        # Verify that the original economic data
        # reproduces the stored feature values.

        for column in self.mutable_features:

            original = frame[column].to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            rebuilt = rebuilt_baseline[
                column
            ].to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            if not np.allclose(

                original,

                rebuilt,

                atol=1e-6,

                rtol=1e-7,

                equal_nan=True,
            ):

                raise ValueError(
                    f"Macro feature parity failed: {column}"
                )

        modified, reports = self.shocks.apply(

            macro,

            normalized,
        )

        rebuilt_scenario = self.rebuild(

            frame,

            modified,

            origin,

            selected,
        )

        result = frame.copy(
            deep=True
        )

        # Replace only genuinely changed features.
        # This guarantees exact identity for
        # unchanged economic inputs.

        for column in self.mutable_features:

            original = rebuilt_baseline[column]

            updated = rebuilt_scenario[column]

            changed = ~(
                original.eq(updated)

                | (
                    original.isna()

                    & updated.isna()
                )
            ).fillna(False)

            result.loc[
                changed,
                column,
            ] = updated.loc[
                changed
            ]

        immutable = [

            column

            for column in frame.columns

            if column not in self.mutable_features
        ]

        pd.testing.assert_frame_equal(

            frame[immutable],

            result[immutable],

            check_exact=True,
        )

        return {
            "features": result,

            "baseline_features": frame,

            "macro_scenario": modified,

            "shock_reports": reports,

            "selected_drivers":
                selected,
        }
