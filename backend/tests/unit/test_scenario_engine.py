
import numpy as np
import pandas as pd
import pytest

from app.pipeline.simulation.contracts import (
    ScenarioRequest,
)

from app.pipeline.simulation.engine import (
    ScenarioEngine,
)


@pytest.fixture
def baseline():

    return pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.Timestamp(
            "2026-11-01"
        ),

        "Horizon": 1,

        "SKU_ID": [
            "A", "B", "C",
        ],

        "Region": [
            "India", "Europe", "India",
        ],

        "Product_Family": [
            "Brakes", "Motors", "Brakes",
        ],

        "Point_Forecast": [
            100.0, 200.0, 0.0,
        ],

        "P10": [
            80.0, 160.0, 0.0,
        ],

        "P50": [
            100.0, 200.0, 0.0,
        ],

        "P90": [
            120.0, 240.0, 0.0,
        ],

        "Quantile_Method":
            "empirical_residual",

        "Lifecycle_Fixed_Zero": [
            False, False, True,
        ],
    })


def shock(
    percentage=20,
    scope=None,
    identifier="shock_1",
):

    return {
        "shock_id": identifier,

        "name": "Demand assumption",

        "percentage": percentage,

        "scope": scope or {},

        "rationale":
            "Synthetic planning experiment",
    }


def request(
    shocks=None,
    allow_overlap=False,
):

    return ScenarioRequest(
        name="Synthetic scenario",

        baseline_run_id="synthetic_baseline",

        shocks=shocks or [],

        allow_overlap=allow_overlap,

        allow_provisional=True,
    )


def test_zero_shock_identity(baseline):

    output = ScenarioEngine().run(
        baseline,
        request(),
    )

    assert output["summary"][
        "baseline_units"
    ] == 300

    assert output["summary"][
        "scenario_units"
    ] == 300

    assert output["summary"][
        "delta_units"
    ] == 0


def test_portfolio_shock(baseline):

    result = ScenarioEngine().run(
        baseline,
        request([shock()]),
    )

    assert result["summary"][
        "scenario_units"
    ] == 360

    assert result["summary"][
        "delta_pct"
    ] == pytest.approx(20)


def test_sku_scope(baseline):

    result = ScenarioEngine().run(
        baseline,
        request([
            shock(scope={"sku": "A"})
        ]),
    )

    assert result["summary"][
        "scenario_units"
    ] == 320


def test_region_scope(baseline):

    result = ScenarioEngine().run(
        baseline,
        request([
            shock(
                -10,
                scope={"region": "Europe"},
            )
        ]),
    )

    assert result["summary"][
        "scenario_units"
    ] == 280


def test_family_scope(baseline):

    result = ScenarioEngine().run(
        baseline,
        request([
            shock(
                50,
                scope={"family": "Brakes"},
            )
        ]),
    )

    assert result["summary"][
        "scenario_units"
    ] == 350


def test_structural_zero_protected(baseline):

    result = ScenarioEngine().run(
        baseline,
        request([shock(100)]),
    )

    protected = result["records"].loc[
        result["records"][
            "SKU_ID"
        ].eq("C")
    ].iloc[0]

    assert protected["Scenario_Units"] == 0

    assert protected[
        "Scenario_Multiplier"
    ] == 1

    assert protected["Shock_Count"] == 0


def test_unknown_demand_preserved(baseline):

    baseline.loc[
        0,
        "Point_Forecast",
    ] = np.nan

    result = ScenarioEngine().run(
        baseline,
        request([shock()]),
    )

    assert result["summary"][
        "scenario_units"
    ] is None

    assert result["summary"][
        "unknown_rows"
    ] == 1

    assert result["summary"][
        "scenario_known_units"
    ] == 240


def test_baseline_not_mutated(baseline):

    original = baseline.copy(
        deep=True
    )

    ScenarioEngine().run(
        baseline,
        request([shock()]),
    )

    pd.testing.assert_frame_equal(
        baseline,
        original,
    )


def test_overlap_rejected(baseline):

    with pytest.raises(
        ValueError,
        match="Overlapping",
    ):

        ScenarioEngine().run(
            baseline,

            request([
                shock(),

                shock(
                    10,
                    identifier="shock_2",
                ),
            ]),
        )


def test_explicit_overlap(baseline):

    engine = ScenarioEngine(
        config={
            "execution": {
                "allow_overlapping_shocks":
                    True,
            },
        }
    )

    result = engine.run(
        baseline,

        request(
            [
                shock(20),

                shock(
                    -10,
                    identifier="shock_2",
                ),
            ],

            allow_overlap=True,
        ),
    )

    assert result["summary"][
        "scenario_units"
    ] == pytest.approx(324)


def test_unmatched_shock(baseline):

    with pytest.raises(
        ValueError,
        match="No eligible",
    ):

        ScenarioEngine().run(
            baseline,

            request([
                shock(
                    scope={"sku": "UNKNOWN"}
                )
            ]),
        )


def test_unmatched_date(baseline):

    with pytest.raises(ValueError):

        ScenarioEngine().run(
            baseline,

            request([
                shock(
                    scope={
                        "start": "2027-01-01"
                    },
                )
            ]),
        )


def test_negative_hundred_percent(baseline):

    result = ScenarioEngine().run(
        baseline,
        request([shock(-100)]),
    )

    assert result["summary"][
        "scenario_units"
    ] == 0


def test_zero_baseline_percentage(baseline):

    baseline["Point_Forecast"] = 0.0

    result = ScenarioEngine().run(
        baseline,
        request(),
    )

    assert result["summary"][
        "delta_pct"
    ] is None


def test_scenario_quantiles(baseline):

    result = ScenarioEngine().run(
        baseline,
        request([shock(20)]),
    )

    first = result[
        "records"
    ].loc[
        result["records"]["SKU_ID"].eq("A")
    ].iloc[0]

    assert first["Scenario_P10"] == 96

    assert first["Scenario_P90"] == 144

    assert first[
        "Scenario_Interval_Status"
    ] == "scaled_uncalibrated_scenario"


def test_sensitivity(baseline):

    result = ScenarioEngine().run(
        baseline,

        request([
            shock(
                scope={"sku": "A"}
            ),

            shock(
                -10,
                scope={"sku": "B"},
                identifier="shock_2",
            ),
        ]),
    )

    sensitivity = result[
        "sensitivity"
    ].set_index("shock_id")

    assert sensitivity.loc[
        "shock_1",
        "marginal_impact_units",
    ] == pytest.approx(20)

    assert sensitivity.loc[
        "shock_2",
        "marginal_impact_units",
    ] == pytest.approx(-20)


def test_aggregate_coherence(baseline):

    result = ScenarioEngine().run(
        baseline,
        request([shock()]),
    )

    assert result["families"][
        "scenario_units"
    ].sum() == pytest.approx(
        result["summary"][
            "scenario_units"
        ]
    )

    assert result["regions"][
        "scenario_units"
    ].sum() == pytest.approx(
        result["summary"][
            "scenario_units"
        ]
    )


def test_invalid_percentage():

    with pytest.raises(ValueError):

        request([shock(-101)])


def test_duplicate_shock_ids():

    with pytest.raises(ValueError):

        request([
            shock(),
            shock(),
        ])


def test_invalid_date_range():

    with pytest.raises(ValueError):

        request([
            shock(
                scope={
                    "start": "2027-02-01",
                    "end": "2027-01-01",
                }
            )
        ])
