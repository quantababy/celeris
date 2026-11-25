
import pandas as pd
import pytest

from app.pipeline.anomalies.scoring import (
    AnomalyScorer,
    AnomalyEngine,
)

from app.pipeline.anomalies.taxonomy import (
    TAXONOMY,
)


def test_taxonomy_complete():

    assert len(TAXONOMY) == 14


def test_invalid_weights():

    with pytest.raises(ValueError):

        AnomalyScorer(
            statistical_weight=0.8,
            seasonal_weight=0.8,
        )


def test_severity_thresholds():

    scorer = AnomalyScorer()

    assert scorer.severity(0.10) == "low"
    assert scorer.severity(0.40) == "medium"
    assert scorer.severity(0.70) == "high"
    assert scorer.severity(0.90) == "critical"


def test_combined_evidence():

    row = pd.Series({
        "row_status": "observed",

        "stat_score": 1.0,
        "seasonal_score": 1.0,
        "shift_score": 0.0,

        "stat_detected": True,
        "seasonal_detected": True,
        "shift_detected": False,

        "stat_anomaly_type": "A01",
        "seasonal_anomaly_type": "A04",
    })

    result = AnomalyScorer().evaluate(row)

    assert result["anomaly_detected"]

    assert result["anomaly_score"] == (
        pytest.approx(0.75)
    )

    assert result["severity"] == "high"

    assert result["resolution"] == "review"


def test_structural_classification_priority():

    row = pd.Series({
        "row_status": "observed",

        "stat_detected": True,
        "shift_detected": True,

        "stat_anomaly_type": "A01",
        "shift_anomaly_type": "A06",

        "stat_score": 0.8,
        "shift_score": 0.9,
    })

    result = AnomalyScorer().evaluate(row)

    assert result["primary_anomaly"] == "A06"


def test_unknown_observation_flagged():

    result = AnomalyScorer().evaluate(
        pd.Series({
            "row_status": "unknown",
        })
    )

    assert result["primary_anomaly"] == "A14"

    assert result["anomaly_score"] is None

    assert result["resolution"] == "unresolved"


def test_normal_observation_not_flagged():

    result = AnomalyScorer().evaluate(
        pd.Series({
            "row_status": "observed",
            "stat_detected": False,
        })
    )

    assert not result["anomaly_detected"]


def test_complete_engine():

    values = [100] * 48 + [1000]

    df = pd.DataFrame({
        "Date": pd.date_range(
            "2020-01-01",
            periods=len(values),
            freq="MS",
        ),

        "SKU_ID": ["A"] * len(values),
        "Region": ["India"] * len(values),

        "Units_Observed": values,

        "row_status": [
            "observed"
        ] * len(values),
    })

    original = df.copy(deep=True)

    result = AnomalyEngine().run(df)

    assert len(result) == len(df)

    assert result.iloc[-1]["anomaly_detected"]

    register = AnomalyEngine.register(result)

    assert not register.empty

    assert result.iloc[-1][
        "Units_Observed"
    ] == 1000

    pd.testing.assert_frame_equal(
        original,
        df,
    )
