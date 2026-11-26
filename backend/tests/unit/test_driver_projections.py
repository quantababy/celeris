
import pandas as pd

from app.pipeline.drivers.macro import (
    MacroTransformer,
)

from app.pipeline.drivers.projections import (
    TargetMacroAligner,
)


def snapshot():

    return pd.DataFrame({
        "Date": pd.to_datetime([
            "2026-09-01",
            "2026-10-01",
            "2026-11-01",
        ]),

        "Indicator": [
            "industrial"
        ] * 3,

        "Value": [
            100, 110, 120
        ],

        "Kind": [
            "actual",
            "actual",
            "projection",
        ],
    })


def selected():

    return pd.DataFrame({
        "Indicator": ["industrial"],
        "Lag": [2],
    })


def align(target, source=None):

    if source is None:

        source = snapshot()

    transformed = (
        MacroTransformer().transform(
            source
        )
    )

    return TargetMacroAligner(
        ["industrial"],
        method="level",
    ).features(
        target,
        selected(),
        transformed,
        source,
    )


def test_historical_target_alignment():

    result = align(
        "2026-11-01"
    )

    assert result[
        "macro_industrial_target_value"
    ] == 100

    assert result[
        "macro_industrial_target_uses_projection"
    ] == 0


def test_projected_target_alignment():

    result = align(
        "2027-01-01"
    )

    assert result[
        "macro_industrial_target_value"
    ] == 120

    assert result[
        "macro_industrial_target_uses_projection"
    ] == 1


def test_unavailable_projection():

    result = align(
        "2027-05-01"
    )

    assert result[
        "macro_industrial_target_available"
    ] == 0

    assert pd.isna(
        result[
            "macro_industrial_target_value"
        ]
    )


def test_transformation_projection_dependency():

    source = snapshot()

    transformed = (
        MacroTransformer().transform(
            source
        )
    )

    result = TargetMacroAligner(
        ["industrial"],
        method="diff_1",
    ).features(
        "2027-01-01",
        selected(),
        transformed,
        source,
    )

    assert result[
        "macro_industrial_target_value"
    ] == 10

    assert result[
        "macro_industrial_target_uses_projection"
    ] == 1


def test_unselected_driver():

    source = snapshot()

    result = TargetMacroAligner(
        ["industrial"]
    ).features(
        "2027-01-01",

        selected().iloc[:0],

        MacroTransformer().transform(
            source
        ),

        source,
    )

    assert result[
        "macro_industrial_target_selected"
    ] == 0

    assert pd.isna(
        result[
            "macro_industrial_target_value"
        ]
    )
