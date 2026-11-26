
import pandas as pd
import pytest

from app.pipeline.simulation.macro_contracts import (
    MacroScenarioRequest,
)

from app.pipeline.simulation.feature_rebuilding import (
    FrozenMacroFeatures,
)


@pytest.fixture
def config():

    return {

        "indicators": ["ipi"],

        "availability": {
            "contracts_confirmed": True,

            "allow_projections": True,
        },

        "transformations": {

            "methods": [
                "level",
                "diff_1",
            ],
        },

        "leadlag": {

            "indicator_transform":
                "diff_1",

            "maximum_lag": 12,
        },

        "features": {

            "include_target_aligned":
                True,
        },
    }


@pytest.fixture
def macro():

    return pd.DataFrame({

        "Date": [
            "2026-10-01",
            "2026-11-01",
            "2026-12-01",
        ],

        "Indicator": "IPI",

        "Value": [
            100.0,
            110.0,
            120.0,
        ],

        "Available_Date":
            "2026-10-01",

        "Kind": [
            "actual",
            "projection",
            "projection",
        ],

        "Scenario": "baseline",
    })


@pytest.fixture
def features():

    return pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.to_datetime([
            "2026-11-01",
            "2026-12-01",
        ]),

        "SKU_ID": "A",

        "Region": "India",

        "Horizon": [1, 2],

        "lag_1": [100.0, 100.0],

        "macro_ipi_level_lag_0": [
            100.0, 100.0,
        ],

        "macro_ipi_target_selected": [
            1, 1,
        ],

        "macro_ipi_target_lead": [
            0, 0,
        ],

        "macro_ipi_target_value": [
            10.0, 10.0,
        ],

        "macro_ipi_target_available": [
            1, 1,
        ],

        "macro_ipi_target_uses_projection": [
            1, 1,
        ],
    })


def request(
    magnitude=10,
    shocks=True,
):

    return MacroScenarioRequest(

        name="Economic test",

        baseline_run_id="synthetic",

        origin="2026-10-01",

        shocks=[{
            "shock_id": "ipi_change",

            "indicator": "IPI",

            "operation": "percentage",

            "magnitude": magnitude,

            "start": "2026-11-01",

            "end": "2026-12-01",

            "rationale":
                "Synthetic projection change",

        }] if shocks else [],
    )


def test_rebuild_transformed_values(
    config,
    macro,
    features,
):

    result = FrozenMacroFeatures(
        config
    ).run(

        features,

        macro,

        request(),
    )

    assert result["features"][
        "macro_ipi_target_value"
    ].tolist() == pytest.approx([
        21,
        11,
    ])


def test_historical_features_immutable(
    config,
    macro,
    features,
):

    result = FrozenMacroFeatures(
        config
    ).run(

        features,

        macro,

        request(),
    )

    assert result["features"][
        "lag_1"
    ].tolist() == [100, 100]

    assert result["features"][
        "macro_ipi_level_lag_0"
    ].tolist() == [100, 100]


def test_identity_reconstruction(
    config,
    macro,
    features,
):

    result = FrozenMacroFeatures(
        config
    ).run(

        features,

        macro,

        request(shocks=False),
    )

    pd.testing.assert_frame_equal(

        result["baseline_features"],

        result["features"],
    )


def test_baseline_feature_mismatch(
    config,
    macro,
    features,
):

    features.loc[
        0,
        "macro_ipi_target_value",
    ] = 999

    with pytest.raises(
        ValueError,
        match="feature parity",
    ):

        FrozenMacroFeatures(
            config
        ).run(

            features,

            macro,

            request(),
        )


def test_unconfirmed_contracts(
    config,
):

    config["availability"][
        "contracts_confirmed"
    ] = False

    with pytest.raises(ValueError):

        FrozenMacroFeatures(
            config
        )


def test_projection_disabled(
    config,
):

    config["availability"][
        "allow_projections"
    ] = False

    with pytest.raises(ValueError):

        FrozenMacroFeatures(
            config
        )


def test_original_selection_preserved(
    config,
    macro,
    features,
):

    result = FrozenMacroFeatures(
        config
    ).run(

        features,

        macro,

        request(),
    )

    selected = result[
        "selected_drivers"
    ]

    assert selected[
        "Indicator"
    ].tolist() == ["ipi"]

    assert selected[
        "Lag"
    ].tolist() == [0]


def test_zero_magnitude(
    config,
    macro,
    features,
):

    result = FrozenMacroFeatures(
        config
    ).run(

        features,

        macro,

        request(magnitude=0),
    )

    pd.testing.assert_frame_equal(

        result["baseline_features"],

        result["features"],
    )
