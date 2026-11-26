
import numpy as np
import pytest

from app.pipeline.forecasting.hurdle import (
    HurdleForecaster,
)


def fixture():

    rng = np.random.default_rng(42)

    X = rng.uniform(
        0, 10, size=(300, 3)
    ).astype(np.float32)

    y = np.where(
        X[:, 0] > 5,
        20 + X[:, 1] * 10,
        0,
    )

    return X, y


def model():

    return HurdleForecaster(
        n_estimators=40,
        min_child_samples=5,
        num_threads=2,
        minimum_positive_rows=10,
    )


def test_valid_components():

    X, y = fixture()

    probability, size = model().fit(
        X, y
    ).components(X)

    assert (
        (probability >= 0)
        & (probability <= 1)
    ).all()

    assert (size >= 0).all()


def test_hurdle_expected_demand():

    X, y = fixture()

    engine = model().fit(X, y)

    probability, size = (
        engine.components(X)
    )

    np.testing.assert_allclose(
        engine.predict(X),
        probability * size,
    )


def test_all_zero_demand():

    X, y = fixture()

    prediction = model().fit(
        X,
        np.zeros(len(y)),
    ).predict(X)

    assert np.all(prediction == 0)


def test_all_positive_occurrence():

    X, y = fixture()

    engine = model().fit(
        X,
        np.maximum(y, 1),
    )

    probability, _ = (
        engine.components(X)
    )

    assert np.all(probability == 1)


def test_constant_positive_size():

    X, y = fixture()

    y = np.where(
        y > 0, 100, 0
    )

    _, size = model().fit(
        X, y
    ).components(X)

    assert np.all(size == 100)


def test_few_positive_orders():

    X, y = fixture()

    y = np.zeros(len(y))

    y[:2] = [100, 200]

    engine = model().fit(
        X, y
    )

    _, size = engine.components(X)

    assert np.all(size == 150)


def test_negative_targets_rejected():

    X, y = fixture()

    y[0] = -1

    with pytest.raises(ValueError):

        model().fit(X, y)


def test_unfitted_model_rejected():

    X, _ = fixture()

    with pytest.raises(RuntimeError):

        model().predict(X)
