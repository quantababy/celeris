
from app.pipeline.forecasting.release import (
    evaluate_release,
)


def fixture():

    return {

        "config": {
            "production_enabled": True,
        },

        "summary": {
            "forecast_rows": 57,

            "missing_point_forecasts": 0,

            "missing_intervals": 0,

            "unverified_intervals": 0,
        },

        "cleaning": {
            "ready_for_forecasting": True,
        },

        "anomalies": {
            "ready_for_features": True,
        },

        "features": {
            "ready_for_training": True,
        },

        "backtests": {
            "ready_for_production": True,
        },

        "submission_validation": {
            "valid": True,
        },

        "calibration_verified": True,
    }


def test_all_release_conditions():

    result = evaluate_release(
        **fixture()
    )

    assert result["production_ready"]

    assert not result["blockers"]


def test_production_disabled():

    source = fixture()

    source["config"][
        "production_enabled"
    ] = False

    assert not evaluate_release(
        **source
    )["production_ready"]


def test_cleaning_gate_closed():

    source = fixture()

    source["cleaning"][
        "ready_for_forecasting"
    ] = False

    assert not evaluate_release(
        **source
    )["production_ready"]


def test_missing_points():

    source = fixture()

    source["summary"][
        "missing_point_forecasts"
    ] = 1

    assert not evaluate_release(
        **source
    )["production_ready"]


def test_unverified_intervals():

    source = fixture()

    source["summary"][
        "unverified_intervals"
    ] = 1

    assert not evaluate_release(
        **source
    )["production_ready"]


def test_unverified_calibration():

    source = fixture()

    source["calibration_verified"] = False

    assert not evaluate_release(
        **source
    )["production_ready"]


def test_invalid_submission():

    source = fixture()

    source["submission_validation"] = {
        "valid": False,
    }

    assert not evaluate_release(
        **source
    )["production_ready"]


def test_missing_summary_rejected():

    source = fixture()

    source["summary"] = {}

    assert not evaluate_release(
        **source
    )["production_ready"]
