
import pandas as pd
import pytest

from app.pipeline.product_intelligence.reporting import (
    QUEUE_COLUMNS,
    build_operational_queue,
)


def historical(priority="medium"):

    return pd.DataFrame([{

        "SKU_ID": "OLD",

        "Region": "India",

        "signal": "declining_demand",

        "priority": priority,

        "recommended_review":
            "Review historical demand",

        "automatic_action": False,

    }], columns=QUEUE_COLUMNS)


def exposure():

    return {

        "items": pd.DataFrame([{

            "SKU_ID": "OLD",

            "Region": "India",

            "review_signals":

                "positive_post_eol_forecast"

                "|incomplete_forecast",
        }]),
    }


def coldstart():

    return {

        "items": pd.DataFrame([{

            "SKU_ID": "NEW",

            "Region": "India",

            "coldstart_status":
                "insufficient_evidence",
        }]),
    }


def test_combined_review_queue():

    result = build_operational_queue(

        historical(),

        exposure(),

        coldstart(),
    )

    assert len(result) == 4


def test_high_priority_first():

    result = build_operational_queue(

        historical(),

        exposure(),
    )

    assert result.iloc[0][
        "priority"
    ] == "high"

    assert result.iloc[0][
        "signal"
    ] == "positive_post_eol_forecast"


def test_historical_only():

    result = build_operational_queue(
        historical()
    )

    assert len(result) == 1


def test_empty_queue():

    empty = pd.DataFrame(
        columns=QUEUE_COLUMNS
    )

    result = build_operational_queue(
        empty
    )

    assert result.empty

    assert list(result.columns) == QUEUE_COLUMNS


def test_duplicate_signal_removed():

    frame = historical()

    duplicated = pd.concat(
        [frame, frame],
        ignore_index=True,
    )

    result = build_operational_queue(
        duplicated
    )

    assert len(result) == 1


def test_invalid_priority_rejected():

    with pytest.raises(ValueError):

        build_operational_queue(
            historical(priority="invalid")
        )


def test_no_automatic_actions():

    result = build_operational_queue(

        historical(),

        exposure(),

        coldstart(),
    )

    assert not result[
        "automatic_action"
    ].any()


def test_unknown_signal_ignored():

    future = exposure()

    future["items"][
        "review_signals"
    ] = "unsupported"

    result = build_operational_queue(

        historical(),

        future,
    )

    assert len(result) == 1


def test_input_immutability():

    frame = historical()

    original = frame.copy(
        deep=True
    )

    build_operational_queue(

        frame,

        exposure(),

        coldstart(),
    )

    pd.testing.assert_frame_equal(
        frame,
        original,
    )
