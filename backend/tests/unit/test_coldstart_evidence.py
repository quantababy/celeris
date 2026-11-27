
import pandas as pd
import pytest

from app.pipeline.product_intelligence.coldstart_evidence import (
    ColdStartEvidence,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)


def inference():

    return pd.DataFrame({

        "Origin":
            pd.Timestamp("2026-10-01"),

        "Target_Date":
            pd.date_range(
                "2026-11-01",
                periods=3,
                freq="MS",
            ),

        "SKU_ID": "NEW",

        "Region": "India",

        "Horizon": [1, 2, 3],

        "rolling_12_count": 3,

        "Predecessor_SKU": "OLD",

        "predecessor_rolling_6_mean":
            98.0,

        "hierarchy_family_region_coverage":
            0.90,

        "hierarchy_family_region_peer_mean":
            80.0,

        "hierarchy_family_region_peer_count":
            5,

        "hierarchy_family_coverage":
            0.95,

        "hierarchy_family_peer_mean":
            85.0,

        "hierarchy_family_peer_count":
            10,
    })


def forecasts():

    frame = inference()[
        FORECAST_KEYS
    ].copy()

    frame["Point_Forecast"] = 98.0

    frame["Selected_Model"] = "coldstart"

    return frame


def candidates():

    frame = inference()[
        FORECAST_KEYS
    ].copy()

    frame["Model"] = "coldstart"

    frame["Prediction"] = 98.0

    frame["Method"] = "predecessor_mean"

    return frame


def test_predecessor_supported():

    result = ColdStartEvidence().run(

        inference(),

        forecasts(),

        candidates(),
    )["items"].iloc[0]

    assert result["coldstart_status"] == (
        "predecessor_supported"
    )

    assert result[
        "predecessor_mean_units"
    ] == 98


def test_coldstart_candidate_evidence():

    result = ColdStartEvidence().run(

        inference(),

        forecasts(),

        candidates(),
    )["items"].iloc[0]

    assert result[
        "coldstart_candidate_rows"
    ] == 3

    assert result[
        "coldstart_candidate_methods"
    ] == "predecessor_mean"


def test_selected_model_evidence():

    result = ColdStartEvidence().run(

        inference(),

        forecasts(),

        candidates(),
    )["items"].iloc[0]

    assert result[
        "coldstart_selected_rows"
    ] == 3

    assert result[
        "complete_final_forecast_units"
    ] == 294


def test_peer_supported():

    frame = inference()

    frame["Predecessor_SKU"] = pd.NA

    frame[
        "predecessor_rolling_6_mean"
    ] = pd.NA

    result = ColdStartEvidence().run(

        frame,

        forecasts(),
    )["items"].iloc[0]

    assert result["coldstart_status"] == (
        "peer_supported"
    )


def test_sufficient_history():

    frame = inference()

    frame["rolling_12_count"] = 10

    result = ColdStartEvidence().run(

        frame,

        forecasts(),
    )["items"].iloc[0]

    assert result["coldstart_status"] == (
        "sufficient_history"
    )


def test_insufficient_evidence():

    frame = inference()

    frame["Predecessor_SKU"] = pd.NA

    frame[
        "predecessor_rolling_6_mean"
    ] = pd.NA

    frame[
        "hierarchy_family_region_coverage"
    ] = 0.3

    frame[
        "hierarchy_family_coverage"
    ] = 0.4

    result = ColdStartEvidence().run(

        frame,

        forecasts(),
    )["items"].iloc[0]

    assert result["coldstart_status"] == (
        "insufficient_evidence"
    )

    assert result["review_required"]


def test_unknown_history():

    frame = inference()

    frame["rolling_12_count"] = pd.NA

    result = ColdStartEvidence().run(

        frame,

        forecasts(),
    )["items"].iloc[0]

    assert result["coldstart_status"] == (
        "unknown_history"
    )


def test_mismatched_keys():

    with pytest.raises(
        ValueError,
        match="key mismatch",
    ):

        ColdStartEvidence().run(

            inference(),

            forecasts().iloc[:2],
        )


def test_varying_origin_evidence():

    frame = inference()

    frame.loc[
        0,
        "rolling_12_count",
    ] = 5

    with pytest.raises(
        ValueError,
        match="varies",
    ):

        ColdStartEvidence().run(

            frame,

            forecasts(),
        )


def test_invalid_peer_coverage():

    frame = inference()

    frame[
        "hierarchy_family_coverage"
    ] = 1.5

    with pytest.raises(
        ValueError,
        match="Invalid peer coverage",
    ):

        ColdStartEvidence().run(

            frame,

            forecasts(),
        )


def test_no_fabricated_confidence():

    output = ColdStartEvidence().run(

        inference(),

        forecasts(),

        candidates(),
    )

    assert output["items"][
        "confidence_score"
    ].isna().all()

    assert not output["summary"][
        "confidence_calibrated"
    ]


def test_candidate_selection_distinction():

    final = forecasts()

    final["Selected_Model"] = (
        "lightgbm_tweedie"
    )

    result = ColdStartEvidence().run(

        inference(),

        final,

        candidates(),
    )["items"].iloc[0]

    assert result[
        "coldstart_candidate_rows"
    ] == 3

    assert result[
        "coldstart_selected_rows"
    ] == 0


def test_self_predecessor_not_supported():

    frame = inference()

    frame["Predecessor_SKU"] = "NEW"

    result = ColdStartEvidence().run(

        frame,

        forecasts(),
    )["items"].iloc[0]

    assert not result[
        "predecessor_available"
    ]

    assert result["coldstart_status"] == (
        "peer_supported"
    )
