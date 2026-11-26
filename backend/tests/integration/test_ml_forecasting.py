
import numpy as np
import pandas as pd
import pytest

from app.pipeline.features.builder import (
    AdvancedFeatureBuilder,
)

from app.pipeline.forecasting.training import (
    MLForecastEngine,
)

from app.pipeline.forecasting.model_store import (
    ModelStore,
)


@pytest.fixture(scope="module")
def datasets():

    dates = pd.date_range(
        "2019-01-01",
        periods=60,
        freq="MS",
    )

    history = pd.concat([

        pd.DataFrame({
            "Date": dates,

            "SKU_ID": sku,

            "Region": "India",

            "Demand_Unconstrained":
                values,

            "demand_method":
                "observed_proxy",

            "row_status": "observed",
        })

        for sku, values in [

            (
                "A",
                np.arange(60) + 100,
            ),

            (
                "B",
                np.resize(
                    [0, 0, 120],
                    60,
                ),
            ),
        ]

    ], ignore_index=True)

    master = pd.DataFrame({
        "SKU_ID": ["A", "B"],

        "Launch_Date": [
            "2019-01-01"
        ] * 2,

        "Product_Family": [
            "Brakes"
        ] * 2,
    })

    origin = pd.Timestamp(
        "2023-12-01"
    )

    keys = pd.DataFrame([

        {
            "Date": date,
            "SKU_ID": sku,
            "Region": "India",
        }

        for sku in ["A", "B"]

        for date in pd.date_range(
            "2024-01-01",
            periods=19,
            freq="MS",
        )

    ])

    builder = AdvancedFeatureBuilder()

    training = builder.training(
        history,
        master,
        as_of=origin,
    )

    inference = builder.inference(
        history,
        master,
        keys,
        origin=origin,
    )

    return training, inference, origin


@pytest.fixture(scope="module")
def fitted(datasets):

    training, _, origin = datasets

    config = {
        "machine_learning": {

            "num_threads": 2,

            "tweedie": {
                "n_estimators": 20,
                "min_child_samples": 5,
            },

            "hurdle": {
                "n_estimators": 20,
                "min_child_samples": 5,
            },
        },
    }

    return MLForecastEngine(
        config=config
    ).fit(
        training,
        as_of=origin,
    )


def test_integrated_model_training(fitted):

    assert fitted.fitted

    assert fitted.summary[
        "features"
    ] == 146


def test_complete_prediction_output(
    fitted,
    datasets,
):

    _, inference, _ = datasets

    result = fitted.predict(
        inference
    )

    assert len(result) == 38 * 3

    ml = result.loc[
        result["Model"].ne("coldstart")
    ]

    assert ml["Prediction"].notna().all()

    assert ml["Prediction"].ge(0).all()


def test_no_duplicate_forecast_keys(
    fitted,
    datasets,
):

    _, inference, _ = datasets

    result = fitted.predict(
        inference
    )

    assert not result.duplicated([
        "Origin",
        "Target_Date",
        "SKU_ID",
        "Region",
        "Horizon",
        "Model",
    ]).any()


def test_future_trained_model_rejected(
    fitted,
    datasets,
):

    _, inference, _ = datasets

    changed = inference.copy()

    for column in (
        "Origin",
        "Target_Date",
        "history_cutoff",
    ):

        changed[column] = (
            changed[column]
            - pd.DateOffset(months=1)
        )

    with pytest.raises(
        ValueError,
        match="trained after",
    ):

        fitted.predict(changed)


def test_model_store_roundtrip(
    fitted,
    datasets,
    tmp_path,
):

    _, inference, _ = datasets

    store = ModelStore(tmp_path)

    manifest = store.save(
        fitted
    )

    restored = store.load(
        manifest["run_id"]
    )

    first = fitted.predict(
        inference
    )

    second = restored.predict(
        inference
    )

    np.testing.assert_allclose(
        first["Prediction"],
        second["Prediction"],
        rtol=1e-8,
        atol=1e-8,
        equal_nan=True,
    )


def test_model_tampering_rejected(
    fitted,
    tmp_path,
):

    store = ModelStore(tmp_path)

    manifest = store.save(
        fitted
    )

    model_path = (
        tmp_path
        / manifest["run_id"]
        / "tweedie.txt"
    )

    with model_path.open(
        "a",
        encoding="utf-8",
    ) as file:

        file.write("\nmodified\n")

    with pytest.raises(
        ValueError,
        match="checksum mismatch",
    ):

        store.load(
            manifest["run_id"]
        )


def test_future_labels_rejected(datasets):

    training, _, origin = datasets

    changed = training.copy()

    changed.loc[
        changed.index[0],

        "Target_Available_Date",
    ] = origin + pd.DateOffset(
        months=1
    )

    with pytest.raises(ValueError):

        MLForecastEngine().fit(
            changed,
            as_of=origin,
        )
