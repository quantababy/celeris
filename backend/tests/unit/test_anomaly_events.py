
import pandas as pd
import pytest

from app.pipeline.anomalies.events import (
    EventAttributor,
)


def observations():

    return pd.DataFrame({
        "Date": pd.to_datetime([
            "2026-01-01",
            "2026-02-01",
        ]),

        "SKU_ID": ["A", "A"],
        "Region": ["India", "India"],

        "Product_Family": [
            "Brakes", "Brakes"
        ],

        "Units_Observed": [200, 100],

        "stat_baseline": [100, 100],

        "seasonal_baseline": [
            None, None
        ],
    })


def events():

    return pd.DataFrame({
        "Event_ID": ["E1"],

        "Event_Name": [
            "Production contract"
        ],

        "Start_Date": ["2026-01-01"],
        "End_Date": ["2026-01-31"],

        "SKU_ID": ["A"],
        "Region": ["India"],

        "Expected_Direction": [
            "increase"
        ],
    })


def test_matching_event():

    result = EventAttributor().attribute(
        observations(),
        events(),
    )

    assert result.iloc[0]["event_supported"]

    assert result.iloc[0]["event_ids"] == [
        "E1"
    ]


def test_no_date_overlap():

    result = EventAttributor().attribute(
        observations(),
        events(),
    )

    assert result.iloc[1]["event_count"] == 0


def test_wrong_sku():

    event = events()

    event["SKU_ID"] = "B"

    result = EventAttributor().attribute(
        observations(),
        event,
    )

    assert result["event_count"].sum() == 0


def test_wrong_region():

    event = events()

    event["Region"] = "Europe"

    result = EventAttributor().attribute(
        observations(),
        event,
    )

    assert result["event_count"].sum() == 0


def test_wrong_direction():

    event = events()

    event["Expected_Direction"] = (
        "decrease"
    )

    result = EventAttributor().attribute(
        observations(),
        event,
    )

    assert result.iloc[0]["event_count"] == 1

    assert not result.iloc[0][
        "event_supported"
    ]


def test_global_event_disabled():

    event = events()

    event["SKU_ID"] = "*"
    event["Region"] = "*"

    result = EventAttributor().attribute(
        observations(),
        event,
    )

    assert result["event_count"].sum() == 0


def test_global_event_enabled():

    event = events()

    event["SKU_ID"] = "*"
    event["Region"] = "*"

    result = EventAttributor(
        allow_global_events=True
    ).attribute(
        observations(),
        event,
    )

    assert result.iloc[0]["event_supported"]


def test_overlap_fraction():

    fraction = EventAttributor.overlap_fraction(
        "2026-01-01",
        "2026-01-10",
        "2026-01-20",
    )

    assert fraction == pytest.approx(
        11 / 31
    )


def test_invalid_event_range():

    event = events()

    event["End_Date"] = "2025-01-01"

    with pytest.raises(ValueError):

        EventAttributor().prepare(event)
