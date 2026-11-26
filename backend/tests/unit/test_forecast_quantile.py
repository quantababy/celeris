
import numpy as np
import pytest

from app.pipeline.forecasting.quantile import (
    QuantileForecaster,
)


def fixture():

    rng = np.random.default_rng(42)

    X = rng.uniform(
        0, 10, size=(200, 3)
    ).astype(np.float32)

    y = np.maximum(
        0,

        X[:, 0] * 10
        + rng.normal(0, 5, len(X)),
    )

    return X, y


def model():

    return QuantileForecaster(
        n_estimators=20,
        min_child_samples=5,
        num_threads=2,
    )


def test_quantile_output_shape():

    X, y = fixture()

    result = model().fit(
        X, y
    ).predict(X)

    assert result.shape == (
        len(X), 3
    )

    assert np.isfinite(result).all()


def test_nonnegative_quantiles():

    X, y = fixture()

    result = model().fit(
        X, y
    ).predict(X)

    assert (result >= 0).all()


def test_constant_targets():

    X, y = fixture()

    result = model().fit(
        X,
        np.full(len(y), 100),
    ).predict(X)

    assert np.all(result == 100)


def test_zero_targets():

    X, y = fixture()

    result = model().fit(
        X,
        np.zeros(len(y)),
    ).predict(X)

    assert np.all(result == 0)


def test_unfitted_model():

    X, _ = fixture()

    with pytest.raises(RuntimeError):

        model().predict(X)


def test_invalid_labels():

    X, y = fixture()

    y[0] = -1

    with pytest.raises(ValueError):

        model().fit(X, y)
