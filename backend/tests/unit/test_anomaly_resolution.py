
import pandas as pd

from app.pipeline.anomalies.resolution import (
    AnomalyResolver,
)


def seasonal_peak():

    return {
        "row_status": "observed",

        "Units_Observed": 260,

        "stat_baseline": 100,
        "stat_detected": True,

        "seasonal_baseline": 250,
        "seasonal_observations": 4,
        "seasonal_detected": False,

        "shift_detected": False,

        "anomaly_detected": True,
        "primary_anomaly": "A01",
        "anomaly_category": "statistical",

        "resolution": "review",
        "evidence_codes": ["A01"],
    }


def test_expected_seasonal_peak():

    result = AnomalyResolver().evaluate(
        seasonal_peak()
    )

    assert not result[
        "final_anomaly_detected"
    ]

    assert result["final_resolution"] == (
        "expected_pattern"
    )


def test_insufficient_seasonal_history():

    row = seasonal_peak()

    row["seasonal_observations"] = 1

    result = AnomalyResolver().evaluate(
        row
    )

    assert result[
        "final_anomaly_detected"
    ]


def test_abnormal_seasonal_peak():

    row = seasonal_peak()

    row["Units_Observed"] = 600

    result = AnomalyResolver().evaluate(
        row
    )

    assert result[
        "final_anomaly_detected"
    ]


def test_structural_shift_preserved():

    row = seasonal_peak()

    row["shift_detected"] = True

    row["primary_anomaly"] = "A06"

    result = AnomalyResolver().evaluate(
        row
    )

    assert result["final_anomaly"] == "A06"


def test_event_attribution():

    row = seasonal_peak()

    row["event_supported"] = True

    result = AnomalyResolver().evaluate(
        row
    )

    assert result["final_anomaly"] == "A12"

    assert result["final_resolution"] == (
        "review"
    )


def test_verified_stockout():

    row = seasonal_peak()

    row["demand_method"] = (
        "stockout_accounting"
    )

    row["stockout_detected"] = True

    result = AnomalyResolver().evaluate(
        row
    )

    assert result["final_anomaly"] == "A13"

    assert result["final_resolution"] == (
        "confirmed_stockout"
    )


def test_accounting_conflict_precedence():

    row = seasonal_peak()

    row["event_supported"] = True

    row["reconstruction_issue"] = (
        "Shipments do not reconcile"
    )

    result = AnomalyResolver().evaluate(
        row
    )

    assert result["final_anomaly"] == "A14"

    assert result["final_resolution"] == (
        "unresolved"
    )


def test_original_evidence_retained():

    df = pd.DataFrame([
        seasonal_peak()
    ])

    result = AnomalyResolver().resolve(df)

    assert result.iloc[0][
        "primary_anomaly"
    ] == "A01"

    assert result.iloc[0][
        "final_evidence_codes"
    ] == ["A01"]

    assert not result.iloc[0][
        "final_anomaly_detected"
    ]
