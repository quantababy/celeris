
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)

from app.pipeline.forecasting.probabilistic import (
    ProbabilisticForecastEngine,
)

from app.pipeline.forecasting.conformal import (
    ConformalCalibrator,
)

from app.pipeline.forecasting.segmentation import (
    attach_segments,
)

from app.pipeline.forecasting.calibration import (
    probabilistic_report,
)

from app.pipeline.forecasting.validation import (
    validate_probabilistic,
)

# Reuse the tested Step 19 fixtures.
# This avoids maintaining another copy
# of the synthetic demand dataset.

from test_rolling_backtesting import (
    ORIGINS,
    history,
    config,
    workspace,
    loader,
    results,
)


def attach_labels(frame, labels):

    labels = labels.copy()

    labels["Label_Available_Date"] = (
        pd.to_datetime(
            labels["Target_Date"]
        )
    )

    result = frame.merge(

        labels[
            [
                "Origin",
                "Target_Date",
                "SKU_ID",
                "Region",
                "Actual",
                "Label_Available_Date",
            ]
        ],

        on=[
            "Origin",
            "Target_Date",
            "SKU_ID",
            "Region",
        ],

        how="left",

        validate="one_to_one",
    )

    return result


@pytest.fixture(scope="module")
def probabilistic_results(
    loader,
    results,
    config,
):

    settings = {
        **config,

        "probabilistic": {

            "quantile_model": {
                "n_estimators": 20,

                "min_child_samples": 5,
            },

            "residuals": {

                "minimum_observations": 12,

                "minimum_origins": 2,
            },
        },
    }

    registry = loader.registry()

    selected = results[
        "predictions"
    ]

    selected = selected.loc[
        selected["Model"].eq(
            "selected_policy"
        )
    ].copy()

    raw_history = []

    outputs = []

    for value in ORIGINS:

        origin = pd.Timestamp(value)

        training = loader.training(
            origin,
            registry=registry,
        )

        inference, labels = loader.fold(
            origin
        )

        points = selected.loc[
            selected["Origin"].eq(origin),

            [
                *FORECAST_KEYS,
                "Model",
                "Prediction",
                "Method",
            ],
        ].copy()

        engine = ProbabilisticForecastEngine(
            config=settings
        ).fit(
            training,

            as_of=origin,

            registry=registry,
        )

        raw = engine.predict(
            inference,
            points,
            method="quantile_ml",
        )

        metadata = attach_segments(
            points,
            inference,
        )[
            [
                *FORECAST_KEYS,

                "Demand_Class",

                "Product_Family",

                "Horizon_Band",
            ]
        ]

        raw = raw.merge(
            metadata,
            on=FORECAST_KEYS,
            validate="one_to_one",
        )

        if raw_history:

            previous = pd.concat(
                raw_history,
                ignore_index=True,
            )

        else:

            previous = raw.iloc[:0].copy()

            previous["Actual"] = pd.Series(
                dtype=float
            )

            previous[
                "Label_Available_Date"
            ] = pd.Series(
                dtype="datetime64[ns]"
            )

        conformal = ConformalCalibrator(
            minimum_observations=12,
            minimum_origins=2,
        ).fit(
            previous,

            as_of=origin,
        )

        adjusted = conformal.apply(raw)

        validate_probabilistic(adjusted)

        residual = engine.predict(
            inference,

            points,

            historical_predictions=selected,

            method="empirical_residual",
        )

        # Preserve candidate identity even when
        # an interval is unavailable.

        raw["Candidate"] = "quantile_raw"

        adjusted["Candidate"] = (
            "quantile_conformal"
        )

        residual["Candidate"] = (
            "selected_residual"
        )

        scored_raw = attach_labels(
            raw,
            labels,
        )

        # Only raw out-of-fold predictions
        # enter future conformal calibration.

        raw_history.append(
            scored_raw.copy()
        )

        outputs.extend([
            scored_raw,

            attach_labels(
                adjusted,
                labels,
            ),

            attach_labels(
                residual,
                labels,
            ),
        ])

    return pd.concat(
        outputs,
        ignore_index=True,
    )


def test_probabilistic_row_accounting(
    probabilistic_results,
):

    assert len(
        probabilistic_results
    ) == 5 * 57 * 3


def test_all_direct_quantiles_available(
    probabilistic_results,
):

    direct = probabilistic_results.loc[
        probabilistic_results[
            "Candidate"
        ].eq("quantile_raw")
    ]

    assert direct[
        ["P10", "P50", "P90"]
    ].notna().all().all()


def test_quantile_ordering(
    probabilistic_results,
):

    matrix = probabilistic_results[
        ["P10", "P50", "P90"]
    ].dropna().to_numpy()

    assert (matrix >= 0).all()

    assert (
        np.diff(matrix, axis=1) >= 0
    ).all()


def test_first_fold_residual_abstention(
    probabilistic_results,
):

    frame = probabilistic_results

    first = frame.loc[
        frame["Candidate"].eq(
            "selected_residual"
        )

        & frame["Origin"].eq(
            pd.Timestamp(ORIGINS[0])
        )
    ]

    assert first["P50"].isna().all()


def test_holdout_residual_available(
    probabilistic_results,
):

    frame = probabilistic_results

    final = frame.loc[
        frame["Candidate"].eq(
            "selected_residual"
        )

        & frame["Origin"].eq(
            pd.Timestamp(ORIGINS[-1])
        )
    ]

    assert final["P50"].notna().all()


def test_conformal_never_narrows(
    probabilistic_results,
):

    frame = probabilistic_results

    raw = frame.loc[
        frame["Candidate"].eq(
            "quantile_raw"
        )
    ]

    adjusted = frame.loc[
        frame["Candidate"].eq(
            "quantile_conformal"
        )
    ]

    np.testing.assert_array_less(
        adjusted["P10"].to_numpy(),

        raw["P10"].to_numpy()
        + 1e-8,
    )

    np.testing.assert_array_less(
        raw["P90"].to_numpy(),

        adjusted["P90"].to_numpy()
        + 1e-8,
    )


def test_zero_probability_bounds(
    probabilistic_results,
):

    assert probabilistic_results[
        "Zero_Probability"
    ].between(0, 1).all()


def test_probabilistic_reports(
    probabilistic_results,
):

    report = probabilistic_report(
        probabilistic_results,

        ["Candidate"],
    )

    assert len(report) == 3

    holdout = probabilistic_results.loc[
        probabilistic_results["Origin"].eq(
            pd.Timestamp(ORIGINS[-1])
        )
    ]

    final_report = probabilistic_report(
        holdout,

        ["Candidate"],
    )

    columns = [
        "Candidate",
        "availability_coverage",
        "empirical_coverage",
        "mean_interval_width",
        "mean_pinball_loss",
        "interval_score",
        "median_mae",
        "zero_probability_brier",
    ]

    print("\nPROBABILISTIC PORTFOLIO REPORT")

    print(
        report[columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nPROBABILISTIC HOLDOUT REPORT")

    print(
        final_report[columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nCALIBRATION EVIDENCE")

    print(
        holdout.loc[
            holdout["Candidate"].eq(
                "selected_residual"
            ),

            [
                "SKU_ID",
                "Horizon",
                "P10",
                "P50",
                "P90",

                "Calibration_Level",

                "Calibration_Observations",

                "Calibration_Origins",
            ],
        ].head(10).to_string(
            index=False
        )
    )

    print("\nPROBABILISTIC SUMMARY")

    print({
        "origins": int(
            probabilistic_results[
                "Origin"
            ].nunique()
        ),

        "candidate_methods": int(
            probabilistic_results[
                "Candidate"
            ].nunique()
        ),

        "forecast_rows": len(
            probabilistic_results
        ),

        "holdout_rows": len(holdout),
    })

    print(
        "\nPROBABILISTIC FORECASTING SMOKE TEST PASSED"
    )
