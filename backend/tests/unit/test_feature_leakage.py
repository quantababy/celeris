
import pandas as pd
import pytest

from app.pipeline.features.leakage import (
    LeakageValidator,
)


def fixture():

    return pd.DataFrame({
        "Origin": pd.to_datetime([
            "2026-10-01"
        ]),

        "Target_Date": pd.to_datetime([
            "2026-11-01"
        ]),

        "history_cutoff": pd.to_datetime([
            "2026-10-01"
        ]),

        "Target_Available_Date": pd.to_datetime([
            "2026-11-01"
        ]),

        "SKU_ID": ["A"],
        "Region": ["India"],

        "Horizon": [1],

        "lag_1": [100],

        "Target": [120],
    })


def test_valid_training_data():

    result = LeakageValidator().validate(
        fixture(),
        training_as_of="2026-11-01",
    )

    assert result["status"] == "passed"


def test_future_label_rejected():

    with pytest.raises(ValueError):

        LeakageValidator().validate(
            fixture(),
            training_as_of="2026-10-01",
        )


def test_future_history_rejected():

    source = fixture()

    source["history_cutoff"] = pd.Timestamp(
        "2026-12-01"
    )

    with pytest.raises(ValueError):

        LeakageValidator().validate(
            source,
            training_as_of="2026-12-01",
        )


def test_incorrect_horizon_rejected():

    source = fixture()

    source["Horizon"] = 5

    with pytest.raises(ValueError):

        LeakageValidator().validate(
            source,
            training_as_of="2026-11-01",
        )


def test_raw_target_feature_rejected():

    source = fixture()

    source["Demand_Unconstrained"] = 120

    with pytest.raises(ValueError):

        LeakageValidator().validate(
            source,
            training_as_of="2026-11-01",
        )


def test_model_matrix_excludes_label():

    result = LeakageValidator().model_matrix(
        fixture()
    )

    assert list(result.columns) == [
        "Horizon",
        "lag_1",
    ]


def test_inference_label_rejected():

    with pytest.raises(ValueError):

        LeakageValidator().validate(
            fixture()
        )


def test_unregistered_features_rejected():

    source = fixture()

    source["future_sales"] = 999

    with pytest.raises(ValueError):

        LeakageValidator().validate(
            source,
            training_as_of="2026-11-01",
        )
