
from copy import deepcopy

import pytest

from app.pipeline.exceptions.engine import (
    ExceptionEngine,
)

from app.pipeline.exceptions.prioritization import (
    PriorityPolicy,
)


def make_signal(
    code="declining_demand",
    source="lifecycle",
    sku="A",
    region="India",
    run_id="run-a",
    evidence_status="provisional",
    impacts=None,
):

    return {

        "source": source,

        "signal": code,

        "title": code.replace("_", " "),

        "description":
            "Synthetic operational review signal",

        "scope": {

            "sku": sku,

            "region": region,
        },

        "severity": "medium",

        "evidence": [{

            "source": source,

            "run_id": run_id,

            "artifact":
                f"reports/{source}.parquet",

            "artifact_sha256": "a" * 64,

            "record_reference":
                f"{sku}:{region}:{code}",

            "status": evidence_status,

            "provisional":
                evidence_status != "verified",
        }],

        "impacts": impacts or [],

        "recommended_review":
            "Investigate source evidence",
    }


def test_empty_exception_engine():

    result = ExceptionEngine().run([])

    assert result["summary"][
        "unique_exceptions"
    ] == 0

    assert result["groups"] == []


def test_exact_duplicate_removed():

    signal = make_signal()

    result = ExceptionEngine().run(
        [signal, signal]
    )

    assert result["summary"][
        "unique_exceptions"
    ] == 1

    assert result["summary"][
        "duplicate_signals_removed"
    ] == 1

    assert result["summary"][
        "evidence_references"
    ] == 1


def test_multiple_runs_preserve_evidence():

    result = ExceptionEngine().run([

        make_signal(run_id="run-a"),

        make_signal(run_id="run-b"),
    ])

    assert len(result["exceptions"]) == 1

    assert len(
        result["exceptions"][0]["evidence"]
    ) == 2


def test_related_signals_grouped():

    result = ExceptionEngine().run([

        make_signal(),

        make_signal(
            code="confirmed_stockout",
            source="stockout",
        ),
    ])

    assert len(result["exceptions"]) == 2

    assert len(result["groups"]) == 1

    assert result["groups"][0][
        "exception_count"
    ] == 2


def test_regions_remain_separate():

    result = ExceptionEngine().run([

        make_signal(region="India"),

        make_signal(region="Europe"),
    ])

    assert len(result["groups"]) == 2


def test_priority_ordering():

    result = ExceptionEngine().run([

        make_signal(
            code="growing_demand"
        ),

        make_signal(
            code="declining_demand"
        ),

        make_signal(
            code="approaching_eol"
        ),

        make_signal(

            code="source_integrity_failure",

            source="data_quality",
        ),
    ])

    assert [

        item["priority"]

        for item in result["exceptions"]

    ] == [

        "critical",

        "high",

        "medium",

        "review",
    ]


def test_unknown_signal_default():

    result = ExceptionEngine().run([

        make_signal(
            code="unmapped_signal"
        ),
    ])

    assert result["exceptions"][0][
        "priority"
    ] == "review"


def test_priority_rule_conflict():

    with pytest.raises(ValueError):

        PriorityPolicy({

            "high": ["same_signal"],

            "medium": ["same_signal"],
        })


def test_evidence_uncertainty_preserved():

    result = ExceptionEngine().run([

        make_signal(

            evidence_status="verified",

            run_id="run-a",
        ),

        make_signal(

            evidence_status="unverified",

            run_id="run-b",
        ),
    ])

    assert result["exceptions"][0][
        "evidence_status"
    ] == "unverified"


def test_impact_not_double_counted():

    impact = {

        "metric": "demand_adjustment",

        "value": 60,

        "unit": "units",
    }

    result = ExceptionEngine().run([

        make_signal(
            impacts=[impact]
        ),

        make_signal(

            run_id="run-b",

            impacts=[impact],
        ),
    ])

    impacts = result[
        "exceptions"
    ][0]["impacts"]

    assert len(impacts) == 1

    assert impacts[0]["value"] == 60


def test_conflicting_impacts_flagged():

    first = {

        "metric": "demand_adjustment",

        "value": 60,

        "unit": "units",
    }

    second = {

        **first,

        "value": 80,
    }

    result = ExceptionEngine().run([

        make_signal(
            impacts=[first]
        ),

        make_signal(

            run_id="run-b",

            impacts=[second],
        ),
    ])

    item = result["exceptions"][0]

    assert item["impacts"] == []

    assert "Conflicting impact" in (
        item["description"]
    )


def test_distinct_currencies_preserved():

    result = ExceptionEngine().run([

        make_signal(

            impacts=[{

                "metric": "estimated_cost",

                "value": 100,

                "unit": "currency",

                "currency": "INR",
            }],
        ),

        make_signal(

            run_id="run-b",

            impacts=[{

                "metric": "estimated_cost",

                "value": 100,

                "unit": "currency",

                "currency": "USD",
            }],
        ),
    ])

    impacts = result[
        "exceptions"
    ][0]["impacts"]

    assert len(impacts) == 2


def test_deterministic_output():

    engine = ExceptionEngine()

    signals = [

        make_signal(run_id="run-b"),

        make_signal(run_id="run-a"),

        make_signal(
            code="approaching_eol"
        ),
    ]

    assert engine.run(signals) == (

        engine.run(
            list(reversed(signals))
        )
    )


def test_input_not_modified():

    signals = [
        make_signal()
    ]

    original = deepcopy(signals)

    ExceptionEngine().run(signals)

    assert signals == original


def test_no_automatic_actions():

    result = ExceptionEngine().run([

        make_signal(
            code="approaching_eol"
        )
    ])

    assert not result["summary"][
        "automatic_actions"
    ]

    assert not result["exceptions"][0][
        "automatic_action"
    ]

    assert result["exceptions"][0][
        "status"
    ] == "open"


def test_maximum_signal_limit():

    engine = ExceptionEngine({

        "limits": {

            "maximum_input_signals": 1,
        },

        "priority": {},
    })

    with pytest.raises(
        ValueError,
        match="signal limit",
    ):

        engine.run([

            make_signal(),

            make_signal(),
        ])


def test_maximum_evidence_limit():

    engine = ExceptionEngine({

        "limits": {

            "maximum_evidence_per_exception": 1,
        },

        "priority": {},
    })

    with pytest.raises(
        ValueError,
        match="evidence limit",
    ):

        engine.run([

            make_signal(run_id="run-a"),

            make_signal(run_id="run-b"),
        ])


def test_unscoped_signals_not_grouped():

    first = make_signal(

        sku=None,

        region=None,
    )

    second = make_signal(

        code="source_integrity_failure",

        sku=None,

        region=None,
    )

    result = ExceptionEngine().run(
        [first, second]
    )

    assert len(result["groups"]) == 2


def test_exception_engine_smoke():

    signals = [

        make_signal(
            code="declining_demand"
        ),

        make_signal(

            code="declining_demand",

            run_id="run-b",
        ),

        make_signal(
            code="approaching_eol"
        ),

        make_signal(

            code="confirmed_stockout",

            source="stockout",
        ),

        make_signal(

            code="existing_backorders",

            source="procurement",
        ),

        make_signal(

            code="growing_demand",

            sku="B",
        ),
    ]

    result = ExceptionEngine().run(
        signals
    )

    summary = result["summary"]

    assert summary["input_signals"] == 6

    assert summary["unique_exceptions"] == 5

    assert summary["duplicate_signals_removed"] == 1

    assert summary["exception_groups"] == 2

    assert summary["high_priority_exceptions"] == 2

    assert summary["priority_counts"] == {

        "high": 2,

        "medium": 2,

        "review": 1,
    }

    print("\nEXCEPTION ENGINE SUMMARY")

    print(summary)

    print("\nPRIORITIZED EXCEPTIONS")

    for item in result["exceptions"]:

        print({

            "sku": item["scope"]["sku"],

            "region": item["scope"]["region"],

            "signal": item["signal"],

            "priority": item["priority"],

            "evidence": len(item["evidence"]),
        })

    print("\nEXCEPTION GROUPS")

    print(result["groups"])

    print("\nEXCEPTION ENGINE SMOKE TEST PASSED")
