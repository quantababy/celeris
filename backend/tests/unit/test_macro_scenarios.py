
import pandas as pd
import pytest

from app.pipeline.simulation.macro_contracts import (
    MacroScenarioRequest,
)

from app.pipeline.simulation.macro_shocks import (
    MacroShockEngine,
)


@pytest.fixture
def macro():

    return pd.DataFrame({

        "Date": [
            "2026-10-01",
            "2026-11-01",
            "2026-11-01",
            "2026-11-01",
            "2026-12-01",
            "2026-12-01",
        ],

        "Indicator": [
            "IPI", "IPI", "IPI",
            "IPI", "IPI", "GDP",
        ],

        "Value": [
            100, 102, 105,
            999, 110, 5,
        ],

        "Available_Date": [
            "2026-10-01",
            "2026-09-01",
            "2026-10-01",
            "2027-01-01",
            "2026-10-01",
            "2026-10-01",
        ],

        "Kind": [
            "actual",
            "projection",
            "projection",
            "projection",
            "projection",
            "projection",
        ],

        "Scenario": "baseline",
    })


def make_request(
    shocks=None,
):

    return MacroScenarioRequest(
        name="Industrial stress test",

        baseline_run_id="baseline",

        origin="2026-10-01",

        shocks=shocks or [],
    )


def shock(**changes):

    return {
        "shock_id": "industrial_growth",

        "indicator": "IPI",

        "operation": "percentage",

        "magnitude": 10,

        "start": "2026-11-01",

        "end": "2026-12-01",

        "rationale":
            "Synthetic economic assumption",

        **changes,
    }


def test_latest_projection_shocked(macro):

    output, reports = (
        MacroShockEngine().apply(

            macro,

            make_request([shock()]),
        )
    )

    assert output.loc[
        2, "Value"
    ] == pytest.approx(115.5)

    assert output.loc[
        4, "Value"
    ] == pytest.approx(121)

    assert reports[0][
        "affected_projections"
    ] == 2


def test_earlier_vintage_unchanged(macro):

    output, _ = MacroShockEngine().apply(

        macro,

        make_request([shock()]),
    )

    assert output.loc[
        1, "Value"
    ] == 102


def test_future_revision_unchanged(macro):

    output, _ = MacroShockEngine().apply(

        macro,

        make_request([shock()]),
    )

    assert output.loc[
        3, "Value"
    ] == 999


def test_historical_actual_unchanged(macro):

    output, _ = MacroShockEngine().apply(

        macro,

        make_request([shock()]),
    )

    assert output.loc[
        0, "Value"
    ] == 100


def test_unrelated_indicator_unchanged(macro):

    output, _ = MacroShockEngine().apply(

        macro,

        make_request([shock()]),
    )

    assert output.loc[
        5, "Value"
    ] == 5


def test_source_immutable(macro):

    original = macro.copy(
        deep=True
    )

    MacroShockEngine().apply(

        macro,

        make_request([shock()]),
    )

    pd.testing.assert_frame_equal(

        macro,

        original,
    )


def test_absolute_shock(macro):

    output, _ = MacroShockEngine().apply(

        macro,

        make_request([
            shock(

                operation="absolute",

                magnitude=5,
            )
        ]),
    )

    assert output.loc[
        2, "Value"
    ] == 110


def test_missing_projection_rejected(macro):

    with pytest.raises(
        ValueError,
        match="Incomplete",
    ):

        MacroShockEngine().apply(

            macro,

            make_request([
                shock(
                    end="2027-01-01"
                )
            ]),
        )


def test_historical_shock_rejected():

    with pytest.raises(ValueError):

        make_request([
            shock(
                start="2026-10-01"
            )
        ])


def test_overlapping_macro_shocks(macro):

    with pytest.raises(
        ValueError,
        match="Overlapping",
    ):

        MacroShockEngine().apply(

            macro,

            make_request([
                shock(),

                shock(
                    shock_id="second"
                ),
            ]),
        )


def test_registered_bounds(macro):

    engine = MacroShockEngine(
        indicator_bounds={
            "IPI": (0, 115),
        }
    )

    with pytest.raises(ValueError):

        engine.apply(

            macro,

            make_request([shock()]),
        )


def test_identity_scenario(macro):

    engine = MacroShockEngine()

    output, reports = engine.apply(

        macro,

        make_request(),
    )

    pd.testing.assert_frame_equal(

        output,

        engine.prepare(macro),
    )

    assert reports == []


def test_unknown_indicator_rejected(macro):

    with pytest.raises(ValueError):

        MacroShockEngine().apply(

            macro,

            make_request([
                shock(
                    indicator="UNKNOWN"
                )
            ]),
        )
