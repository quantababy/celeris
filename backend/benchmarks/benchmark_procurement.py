
from pathlib import Path
import gc
import json
import sys
import time
import tracemalloc

import numpy as np
import pandas as pd

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1]),
)

from app.pipeline.procurement.engine import (
    ProcurementEngine,
)

from app.pipeline.procurement.contracts import (
    ProcurementRequest,
)


REGIONS = [
    "India",
    "Europe",
    "North America",
    "South America",
    "East Asia",
    "Middle East",
]


def build_workspace(
    series_count,
    seed=42,
):

    rng = np.random.default_rng(seed)

    months = pd.date_range(
        "2026-11-01",
        periods=19,
        freq="MS",
    )

    rows = []
    requests = []

    for index in range(series_count):

        sku = (
            f"SKU-{index // len(REGIONS):04d}"
        )

        region = REGIONS[
            index % len(REGIONS)
        ]

        monthly = rng.integers(
            100,
            5000,
            size=len(months),
        )

        rows.extend({

            "Target_Date": month,

            "SKU_ID": sku,

            "Region": region,

            "Point_Forecast": float(value),

        } for month, value in zip(
            months,
            monthly,
        ))

        requests.append(
            ProcurementRequest.model_validate({

                "inventory": {
                    "sku": sku,
                    "region": region,
                    "as_of": "2026-11-21",

                    "on_hand": int(
                        rng.integers(0, 2000)
                    ),

                    "on_order": int(
                        rng.integers(0, 500)
                    ),

                    "backorders": int(
                        rng.integers(0, 100)
                    ),
                },

                "supplier": {
                    "lead_time_days": int(
                        rng.integers(10, 60)
                    ),

                    "review_days": 30,

                    "minimum_order_quantity": 100,

                    "pack_size": 25,

                    "maximum_order_quantity": 20000,

                    "unit_cost": 50,

                    "currency": "INR",
                },

                "safety_stock": {
                    "method": "manual",

                    "manual_units": 100,

                    "evidence_reference":
                        "Synthetic benchmark assumption",
                },
            })
        )

    return (
        pd.DataFrame(rows),
        requests,
    )


def benchmark(series_count):

    forecasts, requests = (
        build_workspace(series_count)
    )

    gc.collect()

    start = time.perf_counter()

    engine = ProcurementEngine(
        forecasts
    )

    initialization_seconds = (
        time.perf_counter() - start
    )

    start = time.perf_counter()

    result = engine.batch(requests)

    execution_seconds = (
        time.perf_counter() - start
    )

    # Separate memory measurement so that
    # tracemalloc does not distort timing.

    gc.collect()

    tracemalloc.start()

    try:

        measured = ProcurementEngine(
            forecasts
        ).batch(requests)

        _, peak_memory = (
            tracemalloc.get_traced_memory()
        )

    finally:

        tracemalloc.stop()

    summary = result["summary"]

    assert summary == measured["summary"]

    assert summary[
        "inventory_records"
    ] == series_count

    assert summary[
        "available_recommendations"
    ] == series_count

    assert summary[
        "unavailable_recommendations"
    ] == 0

    for item in result["items"]:

        quantity = item["order"][
            "recommended_units"
        ]

        if quantity:

            assert quantity % 25 == 0

            assert quantity >= 100

            assert quantity <= 20000

    return {

        "series": series_count,

        "forecast_rows": len(forecasts),

        "initialization_seconds":
            initialization_seconds,

        "execution_seconds":
            execution_seconds,

        "records_per_second":
            series_count / execution_seconds,

        "python_peak_memory_mb":
            peak_memory / (1024 ** 2),

        "forecast_dataframe_mb":
            forecasts.memory_usage(
                deep=True
            ).sum() / (1024 ** 2),

        "available_recommendations":
            summary["available_recommendations"],

        "high_priority_records":
            summary["high_priority_records"],

        "recommended_units":
            summary["complete_recommended_units"],
    }


def main():

    results = []

    for size in [100, 1000, 3600]:

        result = benchmark(size)

        results.append(result)

        print(
            json.dumps(
                result,
                indent=2,
            )
        )

    report = pd.DataFrame(results)

    print("\nPROCUREMENT SCALABILITY BENCHMARK")

    print(
        report.round(4).to_string(
            index=False
        )
    )

    destination = (
        Path(__file__).resolve().parents[1]
        / "outputs"
        / "reports"
        / "procurement_benchmark.json"
    )

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    destination.write_text(
        report.to_json(
            orient="records",
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        f"\nBenchmark report: {destination}"
    )

    print(
        "\nPROCUREMENT BENCHMARK PASSED"
    )


if __name__ == "__main__":
    main()
