
import pandas as pd
import pytest

from app.pipeline.features.partitioning import (
    origin_batches,
    compact_features,
)

from app.pipeline.features.registry import (
    FeatureRegistry,
)


def fixture():

    return pd.DataFrame({
        "Origin": pd.date_range(
            "2024-01-01",
            periods=10,
            freq="MS",
        ),
        "SKU_ID": ["A"] * 10,
        "Region": ["India"] * 10,
        "lag_1": [100.0] * 10,
        "Target": [120.0] * 10,
    })


def test_partition_preserves_rows():

    source = fixture()

    batches = list(
        origin_batches(
            source,
            batch_origins=3,
        )
    )

    result = pd.concat(
        batches,
        ignore_index=True,
    )

    pd.testing.assert_frame_equal(
        source,
        result,
    )


def test_partition_size_limit():

    batches = list(
        origin_batches(
            fixture(),
            horizon=19,
            maximum_batch_rows=38,
        )
    )

    assert all(
        len(batch) * 19 <= 38
        for batch in batches
    )


def test_invalid_partition_configuration():

    with pytest.raises(ValueError):

        list(
            origin_batches(
                fixture(),
                batch_origins=0,
            )
        )


def test_compact_float_features():

    result = compact_features(
        fixture(),
        ["lag_1"],
    )

    assert str(
        result["lag_1"].dtype
    ) == "float32"

    assert str(
        result["Target"].dtype
    ) == "float64"


def test_feature_registry():

    registry = FeatureRegistry()

    registry.register(fixture())

    assert registry.export()[
        "feature_count"
    ] == 1


def test_registry_rejects_new_feature():

    registry = FeatureRegistry()

    registry.register(fixture())

    changed = fixture()

    changed["lag_2"] = 90.0

    with pytest.raises(
        ValueError,
        match="schema mismatch",
    ):

        registry.register(changed)


def test_registry_alignment():

    registry = FeatureRegistry()

    source = fixture()

    source["lag_2"] = 90.0

    registry.register(source)

    reordered = source[
        list(reversed(source.columns))
    ]

    result = registry.align(
        reordered
    )

    assert result.columns.tolist()[-2:] == [
        "lag_1",
        "lag_2",
    ]
