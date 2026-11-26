
import numpy as np
import pytest

from app.pipeline.forecasting.tweedie import (
    TweedieForecaster,
)


def fixture():

    rng = np.random.default_rng(42)

    X = rng.uniform(
        0, 10, size=(300, 3)
    ).astype(np.float32)

    y = np.maximum(
        0,

        X[:, 0] * 10
        + rng.normal(0, 2, len(X)),
    )

    return X, y


def model():

    return TweedieForecaster(
        n_estimators=40,
        min_child_samples=5,
        num_threads=2,
    )


def test_tweedie_predictions():

    X, y = fixture()

    result = model().fit(
        X, y
    ).predict(X)

    assert len(result) == len(y)

    assert np.isfinite(result).all()

    assert (result >= 0).all()


def test_zero_targets():

    X, y = fixture()

    result = model().fit(
        X,
        np.zeros(len(y)),
    ).predict(X)

    assert np.all(result == 0)


def test_constant_targets():

    X, y = fixture()

    result = model().fit(
        X,
        np.full(len(y), 100),
    ).predict(X)

    assert np.all(result == 100)


def test_invalid_variance_power():

    with pytest.raises(ValueError):

        TweedieForecaster(
            variance_power=2.5
        )


def test_negative_labels_rejected():

    X, y = fixture()

    y[0] = -10

    with pytest.raises(ValueError):

        model().fit(X, y)


def test_unfitted_model_rejected():

    X, _ = fixture()

    with pytest.raises(RuntimeError):

        model().predict(X)


def test_model_learns_signal():

    X, y = fixture()

    prediction = model().fit(
        X, y
    ).predict(X)

    model_mae = np.abs(
        prediction - y
    ).mean()

    baseline_mae = np.abs(
        y.mean() - y
    ).mean()

    assert model_mae < baseline_mae
