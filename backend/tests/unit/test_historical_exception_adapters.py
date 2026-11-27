
from uuid import uuid4

import pandas as pd
import pytest

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceRegistry,
    ExceptionSourceIntegrityError,
    ExceptionSourceUnavailable,
)

from app.pipeline.exceptions.quality_adapter import (
    QualityExceptionAdapter,
    ARTIFACT as QUALITY_ARTIFACT,
)

from app.pipeline.exceptions.anomaly_adapter import (
    DemandAnomalyExceptionAdapter,
    ARTIFACT as ANOMALY_ARTIFACT,
)

from app.pipeline.exceptions.stockout_adapter import (
    StockoutExceptionAdapter,
    ARTIFACT as STOCKOUT_ARTIFACT,
)

from app.pipeline.exceptions.engine import (
    ExceptionEngine,
)


def workspace(
    root,
    artifact,
    records,
):

    run_id = uuid4().hex

    store = ArtifactStore(
        root,
        run_id,
    )

    frame = pd.DataFrame(records)

    store.write_parquet(
        artifact,
        frame,
    )

    return {

        "run_id": run_id,

        "status": "completed_provisional",

        "ready_for_production": False,

        "artifacts": store.artifacts.copy(),
    }


def registry():

    return ExceptionSourceRegistry(
        allow_provisional=True
    )


def quality_row(**changes):

    return {

        "issue_id": uuid4().hex,

        "rule_id": "R05",

        "filename": "train.csv",

        "row_reference": "42",

        "column": "Units_Sold",

        "issue_type": "invalid_numeric",

        "action": "review",

        "reason": "Invalid numeric field",

        "confidence": 1.0,

        **changes,
    }


def anomaly_row(**changes):

    return {

        "Date": "2026-10-01",

        "SKU_ID": "A",

        "Region": "India",

        "final_anomaly": "A1",

        "final_resolution": "review",

        "final_category": "demand_spike",

        "Units_Observed": 100.0,

        "Demand_Unconstrained": 100.0,

        "Demand_Adjustment": 0.0,

        **changes,
    }


def stockout_row(**changes):

    return {

        "Date": "2026-10-01",

        "SKU_ID": "A",

        "Region": "India",

        "stockout_category":
            "confirmed_stockout",

        "confirmed_stockout": True,

        "stockout_accounting_status":
            "valid",

        "Units_Observed": 100.0,

        "Demand_Unconstrained": 160.0,

        "Demand_Adjustment": 60.0,

        "stockout_lost_sales": 30.0,

        "stockout_backordered": 40.0,

        "stockout_carried_in": 10.0,

        "requested_demand": 160.0,

        "demand_method":
            "stockout_accounting",

        **changes,
    }


def quality_collect(root, rows):

    manifest = workspace(

        root,

        QUALITY_ARTIFACT,

        rows,
    )

    return QualityExceptionAdapter(
        registry()
    ).collect(
        root,
        manifest,
    )


def anomaly_collect(root, rows):

    manifest = workspace(

        root,

        ANOMALY_ARTIFACT,

        rows,
    )

    return DemandAnomalyExceptionAdapter(
        registry()
    ).collect(
        root,
        manifest,
    )


def stockout_collect(root, rows):

    manifest = workspace(

        root,

        STOCKOUT_ARTIFACT,

        rows,
    )

    return StockoutExceptionAdapter(
        registry()
    ).collect(
        root,
        manifest,
    )


def test_quality_review_emitted(tmp_path):

    result = quality_collect(
        tmp_path,
        [quality_row()],
    )

    assert result["emitted_signals"] == 1

    item = result["signals"][0]

    assert item.signal == (
        "quality_invalid_numeric"
    )

    assert item.scope.sku is None

    assert item.scope.entity_reference

    assert item.evidence[0].provisional


@pytest.mark.parametrize(

    "action",

    [
        "corrected",
        "removed",
        "retained",
        "aggregated",
    ],
)
def test_completed_quality_actions_skipped(
    tmp_path,
    action,
):

    result = quality_collect(

        tmp_path,

        [quality_row(action=action)],
    )

    assert result["signals"] == []

    assert result["skipped_rows"] == 1


def test_quality_flagged_emitted(tmp_path):

    result = quality_collect(

        tmp_path,

        [quality_row(action="flagged")],
    )

    assert result["emitted_signals"] == 1

    assert result["signals"][0].severity.value == (
        "medium"
    )


def test_quality_stable_identity(tmp_path):

    first = quality_collect(
        tmp_path,
        [quality_row()],
    )

    second = quality_collect(
        tmp_path,
        [quality_row()],
    )

    result = ExceptionEngine().run(

        first["signals"]

        + second["signals"]
    )

    assert result["summary"][
        "unique_exceptions"
    ] == 1

    assert result["summary"][
        "evidence_references"
    ] == 2


def test_quality_different_columns_not_merged(
    tmp_path,
):

    result = quality_collect(

        tmp_path,

        [

            quality_row(
                column="Units_Sold"
            ),

            quality_row(
                column="Revenue"
            ),
        ],
    )

    normalized = ExceptionEngine().run(
        result["signals"]
    )

    assert normalized["summary"][
        "unique_exceptions"
    ] == 2


def test_quality_duplicate_issue_id(tmp_path):

    row = quality_row()

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        quality_collect(
            tmp_path,
            [row, row],
        )


def test_quality_invalid_action(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        quality_collect(

            tmp_path,

            [quality_row(action="unknown")],
        )


def test_quality_missing_identity(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        quality_collect(

            tmp_path,

            [quality_row(filename=None)],
        )


def test_anomaly_review_emitted(tmp_path):

    result = anomaly_collect(

        tmp_path,

        [anomaly_row()],
    )

    assert result["emitted_signals"] == 1

    item = result["signals"][0]

    assert item.signal == (
        "demand_anomaly_a1"
    )

    assert item.scope.sku == "A"

    assert item.scope.region == "India"


def test_expected_anomaly_skipped(tmp_path):

    result = anomaly_collect(

        tmp_path,

        [

            anomaly_row(

                final_resolution=
                    "expected_pattern"
            )
        ],
    )

    assert result["signals"] == []

    assert result["skipped_rows"] == 1


def test_a13_reserved_for_stockout_adapter(
    tmp_path,
):

    result = anomaly_collect(

        tmp_path,

        [anomaly_row(final_anomaly="A13")],
    )

    assert result["signals"] == []


def test_event_candidate_preserved(tmp_path):

    result = anomaly_collect(

        tmp_path,

        [anomaly_row(final_anomaly="A12")],
    )

    assert result["emitted_signals"] == 1


def test_anomaly_unknown_impact_not_zero(
    tmp_path,
):

    result = anomaly_collect(

        tmp_path,

        [

            anomaly_row(

                Demand_Unconstrained=None,

                Demand_Adjustment=None,
            )
        ],
    )

    impacts = result["signals"][0].impacts

    assert len(impacts) == 1

    assert impacts[0].metric == (
        "observed_units"
    )


def test_anomaly_duplicate_keys(tmp_path):

    row = anomaly_row()

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        anomaly_collect(
            tmp_path,
            [row, row],
        )


def test_anomaly_invalid_code(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        anomaly_collect(

            tmp_path,

            [
                anomaly_row(
                    final_anomaly="INVALID"
                )
            ],
        )


def test_anomaly_missing_key(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        anomaly_collect(

            tmp_path,

            [anomaly_row(SKU_ID=None)],
        )


def test_confirmed_stockout(tmp_path):

    result = stockout_collect(

        tmp_path,

        [stockout_row()],
    )

    item = result["signals"][0]

    assert item.signal == (
        "confirmed_stockout"
    )

    impacts = {

        impact.metric: impact.value

        for impact in item.impacts
    }

    assert impacts["demand_adjustment"] == 60

    assert impacts["known_lost_sales"] == 30

    assert impacts["known_backorders"] == 40

    assert impacts["carried_in_backlog"] == 10

    assert item.evidence[0].status.value == (
        "provisional"
    )


def test_unconfirmed_stockout(tmp_path):

    result = stockout_collect(

        tmp_path,

        [

            stockout_row(

                stockout_category=
                    "unconfirmed_stockout_signal",

                confirmed_stockout=False,
            )
        ],
    )

    item = result["signals"][0]

    assert item.impacts == ()

    assert item.signal == (
        "unconfirmed_stockout_signal"
    )


def test_invalid_accounting(tmp_path):

    result = stockout_collect(

        tmp_path,

        [

            stockout_row(

                stockout_category=
                    "invalid_accounting",

                confirmed_stockout=False,

                stockout_accounting_status=
                    "invalid",
            )
        ],
    )

    assert result["signals"][0].impacts == ()


def test_conflicting_stockout_confirmation(
    tmp_path,
):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        stockout_collect(

            tmp_path,

            [
                stockout_row(
                    confirmed_stockout=False
                )
            ],
        )


def test_invalid_stockout_category(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        stockout_collect(

            tmp_path,

            [

                stockout_row(
                    stockout_category="unknown"
                )
            ],
        )


def test_negative_stockout_adjustment(
    tmp_path,
):

    result = stockout_collect(

        tmp_path,

        [

            stockout_row(

                Demand_Unconstrained=80.0,

                Demand_Adjustment=-20.0,

                requested_demand=80.0,

                stockout_backordered=5.0,

                stockout_lost_sales=5.0,

                stockout_carried_in=30.0,
            )
        ],
    )

    impacts = {

        impact.metric: impact.value

        for impact in result["signals"][0].impacts
    }

    assert impacts["demand_adjustment"] == -20


def test_stockout_duplicate_keys(tmp_path):

    row = stockout_row()

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        stockout_collect(
            tmp_path,
            [row, row],
        )


def test_adapter_missing_source(tmp_path):

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        QualityExceptionAdapter(
            registry()
        ).collect(
            tmp_path,
            None,
        )


def test_adapter_provisional_gate(tmp_path):

    manifest = workspace(

        tmp_path,

        QUALITY_ARTIFACT,

        [quality_row()],
    )

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        QualityExceptionAdapter(

            ExceptionSourceRegistry()

        ).collect(
            tmp_path,
            manifest,
        )


def test_historical_adapters_smoke(tmp_path):

    shared = registry()

    quality_manifest = workspace(

        tmp_path,

        QUALITY_ARTIFACT,

        [

            quality_row(),

            quality_row(
                action="corrected"
            ),
        ],
    )

    anomaly_manifest = workspace(

        tmp_path,

        ANOMALY_ARTIFACT,

        [

            anomaly_row(),

            anomaly_row(

                Date="2026-09-01",

                final_anomaly="A13",
            ),

            anomaly_row(

                Date="2026-08-01",

                final_resolution=
                    "expected_pattern",
            ),
        ],
    )

    stockout_manifest = workspace(

        tmp_path,

        STOCKOUT_ARTIFACT,

        [

            stockout_row(),

            stockout_row(

                Date="2026-09-01",

                stockout_category=
                    "invalid_accounting",

                confirmed_stockout=False,

                stockout_accounting_status=
                    "invalid",
            ),
        ],
    )

    results = [

        QualityExceptionAdapter(
            shared
        ).collect(
            tmp_path,
            quality_manifest,
        ),

        DemandAnomalyExceptionAdapter(
            shared
        ).collect(
            tmp_path,
            anomaly_manifest,
        ),

        StockoutExceptionAdapter(
            shared
        ).collect(
            tmp_path,
            stockout_manifest,
        ),
    ]

    signals = [

        signal

        for result in results

        for signal in result["signals"]
    ]

    assert shared.revalidate()

    output = ExceptionEngine().run(
        signals
    )

    summary = output["summary"]

    assert summary["input_signals"] == 4

    assert summary["unique_exceptions"] == 4

    assert summary["exception_groups"] == 2

    assert summary["source_counts"] == {

        "data_quality": 1,

        "demand_anomaly": 1,

        "stockout": 2,
    }

    assert sum(

        result["source_rows"]

        for result in results

    ) == 7

    assert sum(

        result["skipped_rows"]

        for result in results

    ) == 3

    assert len(shared.inventory()) == 3

    assert not summary["automatic_actions"]

    print(
        "\nHISTORICAL EXCEPTION ADAPTER SUMMARY"
    )

    print(summary)

    print("\nSOURCE INVENTORY")

    print(shared.inventory())

    print("\nNORMALIZED EXCEPTIONS")

    for item in output["exceptions"]:

        print({

            "source": item["source"],

            "signal": item["signal"],

            "scope": item["scope"],

            "priority": item["priority"],

            "evidence": item["evidence_status"],
        })

    print(
        "\nHISTORICAL ADAPTER SMOKE TEST PASSED"
    )
