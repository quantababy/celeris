
from datetime import date

import numpy as np
import pandas as pd
import pytest

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.anomalies.artifacts import (
    AnomalyArtifactStore,
)

from app.services.analytics_service import (
    AnalyticsService,
    AnalyticsUnavailable,
)


@pytest.fixture
def source():

    return pd.DataFrame({

        "Date": pd.to_datetime([
            "2024-01-01",
            "2024-01-01",
            "2025-01-01",
            "2025-01-01",
            "2025-02-01",
            "2025-02-01",
            "2025-02-01",
        ]),

        "SKU_ID": [
            "A", "B", "A", "B",
            "A", "B", "C",
        ],

        "Region": [
            "India", "Europe",
            "India", "Europe",
            "India", "Europe", "India",
        ],

        "Product_Family": [
            "Brakes", "Motors",
            "Brakes", "Motors",
            "Brakes", "Motors", "Brakes",
        ],

        "Units_Observed": [
            100, 200, 110, 240,
            80, np.nan, np.nan,
        ],

        "Demand_Unconstrained": [
            100, 200, 120, 240,
            100, np.nan, np.nan,
        ],

        "Demand_Adjustment": [
            0, 0, 10, 0,
            20, np.nan, np.nan,
        ],

        "row_status": [
            "observed",
            "observed",
            "observed",
            "observed",
            "observed",
            "unknown",
            "structural_zero",
        ],

        "demand_method": [
            "observed_proxy",
            "observed_proxy",
            "stockout_accounting",
            "observed_proxy",
            "stockout_accounting",
            "unknown",
            "unknown",
        ],

        "final_anomaly_detected": [
            False, False, True, False,
            True, True, False,
        ],

        "final_anomaly": [
            None, None, "A13", None,
            "A13", "A14", None,
        ],

        "final_resolution": [
            "review",
            "review",
            "confirmed_stockout",
            "review",
            "confirmed_stockout",
            "unresolved",
            "review",
        ],
    })


@pytest.fixture
def service(tmp_path, source):

    cleaning = ArtifactStore(
        tmp_path,
        "cleaning_fixture",
    )

    cleaning.publish({
        "run_id": "cleaning_fixture",
        "status": "completed_provisional",
    })

    anomalies = AnomalyArtifactStore(
        tmp_path,
        "anomaly_fixture",
    )

    anomalies.write_frame(
        "clean/demand_unconstrained.parquet",
        source,
    )

    anomalies.publish({
        "run_id": "anomaly_fixture",

        "status": "completed_provisional",

        "upstream_run_id": "cleaning_fixture",
    })

    return AnalyticsService(tmp_path)


def test_missing_artifacts(tmp_path):

    with pytest.raises(AnalyticsUnavailable):

        AnalyticsService(tmp_path).summary()


def test_status_available_without_data(tmp_path):

    result = AnalyticsService(tmp_path).status()

    assert result["cleaning"]["status"] == (
        "not_started"
    )


def test_summary_known_demand(service):

    result = service.summary()

    assert result["demand_known_units"] == 760

    assert result["observations"] == 6

    assert result["known_demand_rows"] == 5


def test_unknown_demand_preserved(service):

    result = service.summary()

    assert result["unknown_demand_rows"] == 1

    assert result["complete_demand_units"] is None

    assert result["demand_coverage"] == pytest.approx(
        5 / 6
    )


def test_structural_period_excluded(service):

    result = service.summary()

    assert result["sku_count"] == 2


def test_sku_filter(service):

    result = service.summary(sku="A")

    assert result["demand_known_units"] == 320

    assert result["complete_demand_units"] == 320


def test_family_filter(service):

    result = service.summary(family="Motors")

    assert result["known_demand_rows"] == 2

    assert result["demand_known_units"] == 440


def test_stockout_count(service):

    result = service.summary()

    assert result["confirmed_stockout_rows"] == 2

    assert result["net_demand_adjustment"] == 30


def test_monthly_complete_and_incomplete(service):

    rows = service.monthly()["items"]

    assert len(rows) == 3

    assert rows[0]["demand_units"] == 300

    assert rows[1]["demand_units"] == 360

    assert rows[2]["demand_units"] is None

    assert rows[2]["demand_known_units"] == 100


def test_contribution_totals(service):

    rows = service.contributions(
        dimension="Region",
    )["items"]

    assert sum(
        row["known_units"]
        for row in rows
    ) == 760

    assert sum(
        row["known_demand_share_pct"]
        for row in rows
    ) == pytest.approx(100)


def test_invalid_dimension(service):

    with pytest.raises(ValueError):

        service.contributions(
            dimension="invalid"
        )


def test_seasonality(service):

    rows = service.seasonality()["items"]

    assert rows[0]["calendar_month"] == 1

    assert rows[0]["average_monthly_demand"] == 330

    assert rows[0]["complete_months"] == 2

    assert rows[1]["average_monthly_demand"] is None


def test_yoy_growth(service):

    rows = service.growth()["items"]

    assert rows[0]["yoy_growth_pct"] is None

    assert rows[1]["yoy_growth_pct"] == 20

    assert rows[1]["comparison_coverage"] == 1


def test_stale_run_rejected(service):

    with pytest.raises(AnalyticsUnavailable):

        service.summary(
            run_id="stale_run"
        )


def test_invalid_date_range(service):

    with pytest.raises(ValueError):

        service.summary(
            start=date(2025, 2, 1),
            end=date(2024, 1, 1),
        )


def test_empty_filter_result(service):

    result = service.summary(
        sku="DOES_NOT_EXIST"
    )

    assert result["observations"] == 0

    assert result["demand_coverage"] is None


def test_dimensions(service):

    result = service.dimensions()

    assert set(result["Region"]) == {
        "India",
        "Europe",
    }


def test_unavailable_forecast(service):

    result = service.outlook()

    assert not result["available"]

    assert result["items"] == []
