
import pandas as pd

from app.pipeline.anomalies.scoring import (
    AnomalyEngine,
)

from app.pipeline.anomalies.events import (
    EventAttributor,
)

from app.pipeline.anomalies.stockouts import (
    StockoutEngine,
)

from app.pipeline.anomalies.reconstruction import (
    DemandReconstructor,
)

from app.pipeline.anomalies.resolution import (
    AnomalyResolver,
)


def fixture():

    values = [100] * 36 + [40]

    grid = pd.DataFrame({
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

    stockouts = pd.DataFrame({
        "Date": ["2023-01-01"],

        "SKU_ID": ["A"],
        "Region": ["India"],

        "Shipped_Units": [40],

        "Backordered_Units": [50],

        "Lost_Sales": [30],

        "Carried_In_Backlog": [0],
    })

    events = pd.DataFrame({
        "Event_ID": ["E1"],

        "Event_Name": [
            "Production disruption"
        ],

        "Start_Date": ["2023-01-01"],
        "End_Date": ["2023-01-31"],

        "SKU_ID": ["A"],
        "Region": ["India"],

        "Expected_Direction": [
            "decrease"
        ],
    })

    return grid, stockouts, events


def test_complete_stockout_attribution():

    grid, stockouts, events = fixture()

    scored = AnomalyEngine().run(
        grid
    )

    attributed = EventAttributor().attribute(
        scored,
        events,
    )

    accounting = StockoutEngine().analyze(
        stockouts
    )

    reconstructed = DemandReconstructor(
        contracts_confirmed=True
    ).reconstruct(
        attributed,
        accounting,
    )

    resolved = AnomalyResolver().resolve(
        reconstructed
    )

    last = resolved.iloc[-1]

    assert last["Units_Observed"] == 40

    assert last["Demand_Unconstrained"] == 120

    assert last["event_supported"]

    assert last["final_anomaly"] == "A13"

    assert last["final_resolution"] == (
        "confirmed_stockout"
    )

    assert len(resolved) == len(grid)


def test_event_without_stockout():

    grid, _, events = fixture()

    scored = AnomalyEngine().run(
        grid
    )

    attributed = EventAttributor().attribute(
        scored,
        events,
    )

    result = AnomalyResolver().resolve(
        attributed
    )

    assert result.iloc[-1][
        "final_anomaly"
    ] == "A12"

    assert result.iloc[-1][
        "final_resolution"
    ] == "review"


def test_unverified_contract_remains_unresolved():

    grid, stockouts, events = fixture()

    scored = AnomalyEngine().run(
        grid
    )

    accounting = StockoutEngine().analyze(
        stockouts
    )

    reconstructed = DemandReconstructor(
        contracts_confirmed=False
    ).reconstruct(
        scored,
        accounting,
    )

    result = AnomalyResolver().resolve(
        reconstructed
    )

    assert result.iloc[-1][
        "final_anomaly"
    ] == "A14"

    assert pd.isna(
        result.iloc[-1][
            "Demand_Unconstrained"
        ]
    )
