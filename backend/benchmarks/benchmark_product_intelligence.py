
from pathlib import Path
import gc
import sys
import time
import json

import numpy as np
import pandas as pd

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1]),
)

from app.pipeline.product_intelligence.engine import (
    ProductIntelligenceEngine,
)


REGIONS = [
    "India",
    "Europe",
    "North America",
    "South America",
    "East Asia",
    "Middle East",
]

FAMILIES = [
    "Family_A",
    "Family_B",
    "Family_C",
    "Family_D",
    "Family_E",
    "Family_F",
    "Family_G",
]


def build_workspace(products, seed=42):

    rng = np.random.default_rng(seed)

    dates = pd.date_range(
        "2019-01-01",
        "2026-10-01",
        freq="MS",
    )

    skus = [
        f"SKU-{index:04d}"
        for index in range(products)
    ]

    master = pd.DataFrame({

        "SKU_ID": skus,

        "Product_Family": [
            FAMILIES[index % len(FAMILIES)]
            for index in range(products)
        ],

        "Launch_Date": "2018-01-01",

        "EOL_Date": [
            "2027-01-01"
            if index % 10 == 0
            else None
            for index in range(products)
        ],

        "Predecessor_SKU": [
            skus[index - 1]
            if index % 5 == 1
            else None
            for index in range(products)
        ],
    })

    history = pd.MultiIndex.from_product(
        [
            skus,
            REGIONS,
            dates,
        ],
        names=[
            "SKU_ID",
            "Region",
            "Date",
        ],
    ).to_frame(index=False)

    count = len(history)

    observed = rng.integers(
        10,
        1000,
        size=count,
    ).astype(float)

    stockout = rng.random(count) < 0.02

    backorders = np.where(
        stockout,
        rng.integers(1, 30, size=count),
        0,
    ).astype(float)

    lost_sales = np.where(
        stockout,
        rng.integers(1, 20, size=count),
        0,
    ).astype(float)

    adjustment = backorders + lost_sales

    history["Units_Observed"] = observed

    history["Demand_Unconstrained"] = (
        observed + adjustment
    )

    history["Demand_Adjustment"] = adjustment

    history["demand_method"] = np.where(
        stockout,
        "stockout_accounting",
        "observed_proxy",
    )

    history["row_status"] = "observed"

    history["stockout_accounting_status"] = (
        pd.Series(
            np.where(stockout, "valid", None),
            dtype="string",
        )
    )

    history["stockout_detected"] = stockout

    history["stockout_shipped"] = np.where(
        stockout,
        observed,
        np.nan,
    )

    history["stockout_backordered"] = np.where(
        stockout,
        backorders,
        np.nan,
    )

    history["stockout_lost_sales"] = np.where(
        stockout,
        lost_sales,
        np.nan,
    )

    history["stockout_carried_in"] = np.where(
        stockout,
        0.0,
        np.nan,
    )

    history["requested_demand"] = np.where(
        stockout,
        observed + adjustment,
        np.nan,
    )

    history["final_anomaly"] = np.where(
        stockout,
        "A13",
        "none",
    )

    return master, history


def benchmark(products):

    master, history = build_workspace(
        products
    )

    gc.collect()

    engine = ProductIntelligenceEngine()

    start = time.perf_counter()

    result = engine.run(
        master=master,
        history=history,
        as_of="2026-10-01",
        master_contracts_confirmed=True,
    )

    elapsed = time.perf_counter() - start

    summary = result["summary"]

    stockouts = result["stockouts"]["summary"]

    assert summary["master_products"] == (
        products
    )

    assert summary["represented_series"] == (
        products * len(REGIONS)
    )

    assert summary["verified_master_products"] == (
        products
    )

    assert stockouts["grid_rows"] == len(history)

    assert stockouts["demand_coverage"] == 1.0

    assert stockouts["confirmed_stockout_rows"] == int(
        history["stockout_detected"].sum()
    )

    assert np.isclose(
        stockouts["accounting_net_adjustment"],
        history["Demand_Adjustment"].sum(),
    )

    assert np.isclose(
        stockouts["accounting_lost_sales_units"],
        history["stockout_lost_sales"].sum(),
    )

    assert not summary["production_ready"]

    return {

        "products": products,

        "series": summary["represented_series"],

        "history_rows": len(history),

        "execution_seconds": elapsed,

        "historical_rows_per_second":
            len(history) / elapsed,

        "input_dataframe_mib": (

            master.memory_usage(deep=True).sum()

            + history.memory_usage(deep=True).sum()

        ) / (1024 ** 2),

        "confirmed_stockout_records":
            stockouts["confirmed_stockout_rows"],

        "transition_records":
            summary["transition_records"],

        "review_signals":
            summary["review_signals"],

        "high_priority_signals":
            summary["high_priority_signals"],

        "production_ready": False,
    }


def main():

    records = []

    for size in [50, 200, 600]:

        result = benchmark(size)

        records.append(result)

        print(
            json.dumps(
                result,
                indent=2,
            ),
            flush=True,
        )

    report = pd.DataFrame(records)

    print("\nPRODUCT INTELLIGENCE BENCHMARK")

    print(
        report.round(4).to_string(
            index=False
        )
    )

    destination = (
        Path(__file__).resolve().parents[1]
        / "outputs"
        / "reports"
        / "product_intelligence_benchmark.json"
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

    print(f"\nReport: {destination}")

    print(
        "\nPRODUCT INTELLIGENCE BENCHMARK PASSED"
    )


if __name__ == "__main__":
    main()
