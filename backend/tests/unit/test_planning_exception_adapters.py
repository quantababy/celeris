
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

from app.pipeline.exceptions.forecast_adapter import (
    ForecastExceptionAdapter,
    FORECAST_ARTIFACT,
    METRICS_ARTIFACT,
)

from app.pipeline.exceptions.procurement_adapter import (
    ProcurementExceptionAdapter,
    ARTIFACT as PROCUREMENT_ARTIFACT,
)

from app.pipeline.exceptions.lifecycle_adapter import (
    LifecycleExceptionAdapter,
    ARTIFACT as LIFECYCLE_ARTIFACT,
)

from app.pipeline.exceptions.engine import (
    ExceptionEngine,
)


def registry():

    return ExceptionSourceRegistry(
        allow_provisional=True
    )


def workspace(root, artifacts, **changes):

    identifier = uuid4().hex

    store = ArtifactStore(
        root,
        identifier,
    )

    for name, records in artifacts.items():

        store.write_parquet(
            name,
            pd.DataFrame(records),
        )

    return {

        "run_id": identifier,

        "status": "completed_provisional",

        "ready_for_production": False,

        "artifacts": store.artifacts.copy(),

        **changes,
    }


def forecast_row(**changes):

    return {

        "Origin": "2026-10-01",

        "Target_Date": "2026-11-01",

        "SKU_ID": "A",

        "Region": "India",

        "Horizon": 1,

        "Point_Forecast": 100.0,

        "P10": 60.0,

        "P50": 100.0,

        "P90": 140.0,

        **changes,
    }


def metric_row(**changes):

    return {

        "Report_Level": "holdout",

        "Model": "selected_policy",

        "eligible_observations": 100,

        "scored_observations": 100,

        "coverage": 1.0,

        "wape": 20.0,

        "bias_pct": 5.0,

        **changes,
    }


def procurement_row(**changes):

    return {

        "sku": "A",

        "region": "India",

        "as_of": "2026-11-21",

        "backorders": 100,

        "forecast_coverage": 1.0,

        "inventory_position": 1500,

        "raw_order_quantity": 3800,

        "recommended_units": 3800,

        "unfulfilled_units": 0,

        "estimated_cost": 190000.0,

        "currency": "INR",

        "order_status": "recommended",

        "risk_status": "existing_backorders",

        "physical_stock_gap": 1900.0,

        "excess_inventory_position": 0,

        **changes,
    }


def lifecycle_row(**changes):

    return {

        "SKU_ID": "A",

        "Region": "India",

        "signal": "approaching_eol",

        "priority": "high",

        "recommended_review":
            "Review product EOL boundary",

        "automatic_action": False,

        **changes,
    }


def forecast_collect(root, rows):

    manifest = workspace(

        root,

        {
            FORECAST_ARTIFACT: rows,
        },
    )

    return ForecastExceptionAdapter(
        registry()
    ).collect_forecasts(
        root,
        manifest,
    )


def metric_collect(root, rows, config=None):

    manifest = workspace(

        root,

        {
            METRICS_ARTIFACT: rows,
        },
    )

    return ForecastExceptionAdapter(

        registry(),

        review_config=config,

    ).collect_metrics(
        root,
        manifest,
    )


def procurement_manifest(root, rows, **changes):

    manifest = workspace(

        root,

        {
            PROCUREMENT_ARTIFACT: rows,
        },

        status="completed",

        production_ready=False,

        automatic_purchase_order=False,

        planning_date="2026-11-21",

        source={

            "kind": "baseline",

            "baseline_run_id": "baseline-a",
        },
    )

    manifest["plan_id"] = manifest.pop(
        "run_id"
    )

    manifest.update(changes)

    return manifest


def procurement_collect(root, rows, **changes):

    manifest = procurement_manifest(
        root,
        rows,
        **changes,
    )

    return ProcurementExceptionAdapter(
        registry()
    ).collect(
        root,
        manifest,
    )


def lifecycle_collect(root, rows):

    manifest = workspace(

        root,

        {
            LIFECYCLE_ARTIFACT: rows,
        },

        as_of="2026-10-01",
    )

    return LifecycleExceptionAdapter(
        registry()
    ).collect(
        root,
        manifest,
    )


def codes(result):

    return {

        signal.signal

        for signal in result["signals"]
    }


def test_valid_forecast_no_exception(tmp_path):

    result = forecast_collect(

        tmp_path,

        [forecast_row()],
    )

    assert result["signals"] == []

    assert result["skipped_rows"] == 1


def test_missing_point_forecast(tmp_path):

    result = forecast_collect(

        tmp_path,

        [forecast_row(Point_Forecast=None)],
    )

    assert codes(result) == {
        "incomplete_forecast"
    }


def test_missing_quantile_forecast(tmp_path):

    result = forecast_collect(

        tmp_path,

        [forecast_row(P90=None)],
    )

    assert codes(result) == {
        "incomplete_forecast"
    }


@pytest.mark.parametrize(

    "value",

    [-1.0, float("inf")],
)
def test_invalid_forecast_value(
    tmp_path,
    value,
):

    result = forecast_collect(

        tmp_path,

        [
            forecast_row(
                Point_Forecast=value
            )
        ],
    )

    assert codes(result) == {
        "invalid_forecast_values"
    }


def test_crossing_quantiles(tmp_path):

    result = forecast_collect(

        tmp_path,

        [
            forecast_row(
                P10=120,
                P50=100,
            )
        ],
    )

    assert codes(result) == {
        "invalid_prediction_interval"
    }


def test_forecast_multiple_issues(tmp_path):

    result = forecast_collect(

        tmp_path,

        [
            forecast_row(
                Point_Forecast=-1,
                P90=None,
            )
        ],
    )

    assert codes(result) == {

        "invalid_forecast_values",

        "incomplete_forecast",
    }

    assert result["skipped_rows"] == 0


def test_duplicate_forecast_keys(tmp_path):

    row = forecast_row()

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        forecast_collect(
            tmp_path,
            [row, row],
        )


def test_invalid_forecast_horizon(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        forecast_collect(

            tmp_path,

            [forecast_row(Horizon=2)],
        )


def test_valid_metrics_no_exception(tmp_path):

    result = metric_collect(

        tmp_path,

        [metric_row()],
    )

    assert result["signals"] == []


def test_high_wape(tmp_path):

    result = metric_collect(

        tmp_path,

        [metric_row(wape=40)],
    )

    assert codes(result) == {
        "elevated_forecast_error"
    }


@pytest.mark.parametrize(
    "bias",
    [-20.0, 20.0],
)
def test_excessive_bias(tmp_path, bias):

    result = metric_collect(

        tmp_path,

        [metric_row(bias_pct=bias)],
    )

    assert codes(result) == {
        "excessive_forecast_bias"
    }

    impacts = {

        item.metric: item.value

        for item in result["signals"][0].impacts
    }

    assert impacts["forecast_bias"] == bias


def test_insufficient_evaluation_coverage(
    tmp_path,
):

    result = metric_collect(

        tmp_path,

        [

            metric_row(

                scored_observations=80,

                coverage=0.8,

                wape=80,
            )
        ],
    )

    assert codes(result) == {
        "incomplete_forecast_evaluation"
    }


def test_insufficient_evaluation_observations(
    tmp_path,
):

    result = metric_collect(

        tmp_path,

        [

            metric_row(

                eligible_observations=10,

                scored_observations=10,
            )
        ],
    )

    assert codes(result) == {
        "incomplete_forecast_evaluation"
    }


def test_undefined_wape(tmp_path):

    result = metric_collect(

        tmp_path,

        [metric_row(wape=None)],
    )

    assert codes(result) == {
        "incomplete_forecast_evaluation"
    }


def test_missing_selected_policy(tmp_path):

    result = metric_collect(

        tmp_path,

        [
            metric_row(
                Model="seasonal_naive"
            )
        ],
    )

    assert codes(result) == {
        "incomplete_forecast_evaluation"
    }


def test_metric_duplicate_rejected(tmp_path):

    row = metric_row()

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        metric_collect(
            tmp_path,
            [row, row],
        )


def test_inconsistent_metric_coverage(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        metric_collect(

            tmp_path,

            [metric_row(coverage=0.5)],
        )


def test_configurable_wape_threshold(tmp_path):

    result = metric_collect(

        tmp_path,

        [metric_row(wape=25)],

        config={
            "maximum_wape_pct": 20,
        },
    )

    assert codes(result) == {
        "elevated_forecast_error"
    }


def test_procurement_multiple_flags(tmp_path):

    result = procurement_collect(

        tmp_path,

        [procurement_row()],
    )

    assert codes(result) == {

        "existing_backorders",

        "lead_time_physical_stock_exposure",

        "reorder_required",
    }

    assert result["provisional"]


def test_procurement_currency_preserved(
    tmp_path,
):

    result = procurement_collect(

        tmp_path,

        [procurement_row()],
    )

    signal = next(

        item

        for item in result["signals"]

        if item.signal == "reorder_required"
    )

    cost = next(

        impact

        for impact in signal.impacts

        if impact.metric == "estimated_order_cost"
    )

    assert cost.currency == "INR"

    assert cost.value == 190000


def test_procurement_supplier_constraint(
    tmp_path,
):

    result = procurement_collect(

        tmp_path,

        [

            procurement_row(

                order_status=
                    "capacity_constrained",

                unfulfilled_units=100,
            )
        ],
    )

    assert "supplier_constraint" in codes(
        result
    )


def test_procurement_excess_inventory(tmp_path):

    result = procurement_collect(

        tmp_path,

        [

            procurement_row(

                backorders=0,

                physical_stock_gap=0,

                raw_order_quantity=0,

                recommended_units=0,

                estimated_cost=0,

                excess_inventory_position=500,
            )
        ],
    )

    assert codes(result) == {
        "above_inventory_target"
    }


def test_procurement_incomplete_evidence(
    tmp_path,
):

    result = procurement_collect(

        tmp_path,

        [

            procurement_row(

                physical_stock_gap=None,

                forecast_coverage=0.5,

                raw_order_quantity=None,

                recommended_units=None,

                risk_status="insufficient_data",
            )
        ],
    )

    assert codes(result) == {

        "existing_backorders",

        "insufficient_procurement_evidence",
    }


def test_procurement_unknown_units_not_zero(
    tmp_path,
):

    result = procurement_collect(

        tmp_path,

        [

            procurement_row(

                recommended_units=None,

                estimated_cost=None,
            )
        ],
    )

    signal = next(

        item

        for item in result["signals"]

        if item.signal == "reorder_required"
    )

    assert {

        item.metric

        for item in signal.impacts

    } == {
        "raw_order_quantity"
    }


def test_procurement_invalid_date(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        procurement_collect(

            tmp_path,

            [
                procurement_row(
                    as_of="2026-11-22"
                )
            ],
        )


def test_procurement_missing_currency(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        procurement_collect(

            tmp_path,

            [
                procurement_row(
                    currency=None
                )
            ],
        )


def test_procurement_negative_backorders(
    tmp_path,
):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        procurement_collect(

            tmp_path,

            [
                procurement_row(
                    backorders=-10
                )
            ],
        )


def test_procurement_invalid_plan_identifier(
    tmp_path,
):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        procurement_collect(

            tmp_path,

            [procurement_row()],

            plan_id="../invalid",
        )


def test_procurement_scenario_identity_required(
    tmp_path,
):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        procurement_collect(

            tmp_path,

            [procurement_row()],

            source={

                "kind": "macro_scenario",

                "baseline_run_id": "baseline-a",
            },
        )


def test_procurement_distinct_plans_not_merged(
    tmp_path,
):

    first = procurement_collect(

        tmp_path,

        [procurement_row()],
    )

    second = procurement_collect(

        tmp_path,

        [procurement_row()],

        source={

            "kind": "direct_scenario",

            "baseline_run_id": "baseline-a",

            "scenario_id": "scenario-a",
        },
    )

    result = ExceptionEngine().run(

        first["signals"]

        + second["signals"]
    )

    assert result["summary"][
        "unique_exceptions"
    ] == 6

    assert result["summary"][
        "exception_groups"
    ] == 1


def test_procurement_provisional_gate(tmp_path):

    manifest = procurement_manifest(

        tmp_path,

        [procurement_row()],
    )

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ProcurementExceptionAdapter(

            ExceptionSourceRegistry()

        ).collect(
            tmp_path,
            manifest,
        )


def test_lifecycle_review_emitted(tmp_path):

    result = lifecycle_collect(

        tmp_path,

        [lifecycle_row()],
    )

    assert codes(result) == {
        "approaching_eol"
    }


@pytest.mark.parametrize(

    "code",

    [
        "historical_stockout",
        "incomplete_forecast",
    ],
)
def test_lifecycle_shared_signals_excluded(
    tmp_path,
    code,
):

    result = lifecycle_collect(

        tmp_path,

        [lifecycle_row(signal=code)],
    )

    assert result["signals"] == []

    assert result["excluded_signals"] == {
        code: 1
    }


def test_lifecycle_coldstart_evidence(tmp_path):

    result = lifecycle_collect(

        tmp_path,

        [

            lifecycle_row(

                signal=
                    "insufficient_coldstart_evidence",

                priority="medium",
            )
        ],
    )

    assert codes(result) == {
        "insufficient_coldstart_evidence"
    }


def test_lifecycle_duplicate_keys(tmp_path):

    row = lifecycle_row()

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        lifecycle_collect(

            tmp_path,

            [row, row],
        )


def test_lifecycle_automatic_action_rejected(
    tmp_path,
):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        lifecycle_collect(

            tmp_path,

            [

                lifecycle_row(
                    automatic_action=True
                )
            ],
        )


def test_lifecycle_invalid_priority(tmp_path):

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        lifecycle_collect(

            tmp_path,

            [
                lifecycle_row(
                    priority="normal"
                )
            ],
        )


def test_planning_adapters_smoke(tmp_path):

    shared = registry()

    forecast = workspace(

        tmp_path,

        {

            FORECAST_ARTIFACT: [

                forecast_row(
                    Point_Forecast=None
                )
            ],

            METRICS_ARTIFACT: [

                metric_row(

                    wape=35,

                    bias_pct=-20,
                )
            ],
        },
    )

    procurement = procurement_manifest(

        tmp_path,

        [procurement_row()],
    )

    lifecycle = workspace(

        tmp_path,

        {

            LIFECYCLE_ARTIFACT: [

                lifecycle_row(),

                lifecycle_row(

                    signal="declining_demand",

                    priority="medium",
                ),

                lifecycle_row(

                    signal="historical_stockout",

                    priority="medium",
                ),

                lifecycle_row(

                    signal="incomplete_forecast",

                    priority="medium",
                ),
            ],
        },

        as_of="2026-10-01",
    )

    collected = [

        ForecastExceptionAdapter(
            shared
        ).collect(
            tmp_path,
            forecast,
        ),

        ProcurementExceptionAdapter(
            shared
        ).collect(
            tmp_path,
            procurement,
        ),

        LifecycleExceptionAdapter(
            shared
        ).collect(
            tmp_path,
            lifecycle,
        ),
    ]

    signals = [

        signal

        for report in collected

        for signal in report["signals"]
    ]

    assert shared.revalidate()

    result = ExceptionEngine().run(
        signals
    )

    summary = result["summary"]

    assert summary["input_signals"] == 8

    assert summary["unique_exceptions"] == 8

    assert summary["exception_groups"] == 3

    assert summary["source_counts"] == {

        "forecast": 3,

        "procurement": 3,

        "lifecycle": 2,
    }

    assert summary["priority_counts"] == {

        "high": 3,

        "medium": 5,
    }

    assert len(shared.inventory()) == 4

    assert not summary["production_ready"]

    assert not summary["automatic_actions"]

    print("\nPLANNING EXCEPTION SUMMARY")

    print(summary)

    print("\nVERIFIED SOURCE INVENTORY")

    print(shared.inventory())

    print("\nNORMALIZED EXCEPTIONS")

    for item in result["exceptions"]:

        print({

            "source": item["source"],

            "signal": item["signal"],

            "priority": item["priority"],

            "scope": item["scope"],

            "impacts": item["impacts"],
        })

    print("\nPLANNING ADAPTER SMOKE PASSED")
