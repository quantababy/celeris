
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.preprocessing import (
    FeaturePreprocessor,
)


def fixture():

    return pd.DataFrame({
        "lag_1": [
            100, 200, np.nan, 0
        ],

        "Horizon": [1, 2, 3, 4],

        "demand_class": [
            "smooth",
            "smooth",
            "lumpy",
            "lumpy",
        ],
    })


def test_float32_matrix():

    X = FeaturePreprocessor().fit_transform(
        fixture()
    )

    assert X.dtype == np.float32

    assert X.shape == (4, 3)


def test_missing_numeric_preserved():

    X = FeaturePreprocessor().fit_transform(
        fixture()
    )

    assert np.isnan(X[2, 0])

    assert X[3, 0] == 0


def test_categorical_indices():

    engine = FeaturePreprocessor().fit(
        fixture()
    )

    assert engine.categorical_indices == [2]


def test_unknown_category():

    engine = FeaturePreprocessor().fit(
        fixture()
    )

    changed = fixture()

    changed["demand_class"] = "unknown"

    X = engine.transform(changed)

    assert np.isnan(X[:, 2]).all()


def test_schema_mismatch():

    engine = FeaturePreprocessor().fit(
        fixture()
    )

    changed = fixture()

    changed["lag_2"] = 50

    with pytest.raises(ValueError):

        engine.transform(changed)


def test_column_alignment():

    engine = FeaturePreprocessor().fit(
        fixture()
    )

    first = engine.transform(
        fixture()
    )

    second = engine.transform(
        fixture()[
            [
                "demand_class",
                "Horizon",
                "lag_1",
            ]
        ]
    )

    np.testing.assert_allclose(
        first,
        second,
        equal_nan=True,
    )


def test_training_only_category_fit():

    engine = FeaturePreprocessor().fit(
        fixture()
    )

    assert "future_category" not in (
        engine.categories["demand_class"]
    )


def test_preprocessing_restore():

    first = FeaturePreprocessor().fit(
        fixture()
    )

    second = FeaturePreprocessor.restore(
        first.export()
    )

    np.testing.assert_allclose(
        first.transform(fixture()),
        second.transform(fixture()),
        equal_nan=True,
    )
