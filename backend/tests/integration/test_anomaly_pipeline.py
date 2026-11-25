import pandas as pd
import pytest
import yaml

from app.core.config import settings

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
    read_latest_manifest,
)

from app.pipeline.cleaning.ledger import (
    IssueLedger,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.anomalies.runner import (
    AnomalyRunner,
)

from app.pipeline.anomalies.artifacts import (
    read_anomaly_manifest,
)

from app.services.anomaly_service import (
    AnomalyService,
)


@pytest.fixture
def workspace(tmp_path):

    raw = tmp_path / "raw"
    raw.mkdir()

    output = tmp_path / "outputs"

    config_path = tmp_path / "anomalies.yaml"

    original = (
        settings.BASE_DIR
        / "config"
        / "anomalies.yaml"
    )

    config = yaml.safe_load(
        original.read_text(
            encoding="utf-8"
        )
    )

    config["source_contracts"][
        "events_confirmed"
    ] = True

    config["source_contracts"][
        "stockouts_confirmed"
    ] = True

    config["stockouts"][
        "contracts_confirmed"
    ] = True

    config_path.write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )

    return raw, output, config_path


def make_upstream(
    raw,
    output,
):

    values = [100] * 36 + [40]

    grid = pd.DataFrame({
        "Date": pd.date_range(
            "2020-01-01",
            periods=37,
            freq="MS",
        ),

        "SKU_ID": ["A"] * 37,
        "Region": ["India"] * 37,

        "Units_Observed": values,
        "row_status": ["observed"] * 37,
    })

    master = pd.DataFrame({
        "SKU_ID": ["A"],
        "Product_Family": ["Brakes"],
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

    stockouts.to_csv(
        raw / "stockouts.csv",
        index=False,
    )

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

    events.to_csv(
        raw / "events.csv",
        index=False,
    )

    ledger = IssueLedger()

    ledger.log(
        rule_id="R06",
        filename="train.csv",
        row_reference=10,
        column="Unit_Price",
        issue_type="suspected_scale_error",
        action="review",
        before=5000,
        after=5000,
    )

    store = ArtifactStore(
        output,
        "synthetic_ws1",
    )

    store.write_parquet(
        "clean/grid_full.parquet",
        grid,
    )

    store.write_parquet(
        "clean/sku_master_clean.parquet",
        master,
    )

    store.write_parquet(
        "reports/issue_ledger.parquet",
        ledger.to_dataframe(),
    )

    return store.publish({
        "run_id": "synthetic_ws1",
        "stage": "WS1",
        "status": "completed_provisional",
        "ready_for_forecasting": False,

        "source_fingerprints": {
            "stockouts": fingerprint_file(
                raw / "stockouts.csv"
            ),

            "events": fingerprint_file(
                raw / "events.csv"
            ),
        },
    })


def run_pipeline(workspace):

    raw, output, config = workspace

    return AnomalyRunner(
        raw_dir=raw,
        output_dir=output,
        config_path=config,
    ).run()


def test_missing_upstream(workspace):

    manifest = run_pipeline(workspace)

    assert manifest["status"] == (
        "awaiting_upstream"
    )

    assert not manifest["artifacts"]


def test_complete_ws2_pipeline(workspace):

    raw, output, _ = workspace

    make_upstream(raw, output)

    manifest = run_pipeline(workspace)

    assert manifest["status"] == (
        "completed_provisional"
    ), manifest["blockers"]

    assert manifest["summary"][
        "confirmed_stockouts"
    ] == 1

    assert manifest["summary"][
        "adjusted_observations"
    ] == 1

    assert manifest["summary"][
        "net_demand_adjustment"
    ] == 80

    assert manifest["summary"][
        "quality_issues"
    ] == 1

    path = output / manifest["artifacts"][
        "clean/demand_unconstrained.parquet"
    ]["path"]

    frame = pd.read_parquet(path)

    assert len(frame) == 37

    assert frame.iloc[-1][
        "Demand_Unconstrained"
    ] == 120

    assert frame.iloc[-1][
        "final_anomaly"
    ] == "A13"


def test_manifest_isolation(workspace):

    raw, output, _ = workspace

    make_upstream(raw, output)

    manifest = run_pipeline(workspace)

    assert read_latest_manifest(
        output
    )["run_id"] == "synthetic_ws1"

    assert read_anomaly_manifest(
        output
    )["run_id"] == manifest["run_id"]


def test_tampered_upstream_rejected(workspace):

    raw, output, _ = workspace

    upstream = make_upstream(
        raw,
        output,
    )

    path = output / upstream["artifacts"][
        "clean/grid_full.parquet"
    ]["path"]

    with path.open("ab") as file:

        file.write(b"modified")

    result = run_pipeline(workspace)

    assert result["status"] == "failed"

    assert any(
        "Checksum mismatch" in blocker
        for blocker in result["blockers"]
    )


def test_modified_raw_source_rejected(workspace):

    raw, output, _ = workspace

    make_upstream(raw, output)

    with (raw / "stockouts.csv").open(
        "a",
        encoding="utf-8",
    ) as file:

        file.write("\n")

    result = run_pipeline(workspace)

    assert result["status"] == "failed"


def test_paginated_anomaly_register(workspace):

    raw, output, _ = workspace

    make_upstream(raw, output)

    manifest = run_pipeline(workspace)

    assert manifest["status"] == (
        "completed_provisional"
    )

    service = AnomalyService()
    service.root = output

    page = service.register(
        limit=1,
        anomaly="A13",
        run_id=manifest["run_id"],
    )

    assert page["total"] == 1

    assert len(page["rows"]) == 1

    assert page["rows"][0][
        "final_anomaly"
    ] == "A13"


def test_filtered_demand_series(workspace):

    raw, output, _ = workspace

    make_upstream(raw, output)

    manifest = run_pipeline(workspace)

    assert manifest["status"] == (
        "completed_provisional"
    )

    service = AnomalyService()
    service.root = output

    rows = service.demand_series(
        sku="A",
        region="India",
    )

    assert len(rows) == 37

    assert rows[-1]["observed"] == 40

    assert rows[-1]["unconstrained"] == 120


def test_quality_register(workspace):

    raw, output, _ = workspace

    make_upstream(raw, output)

    manifest = run_pipeline(workspace)

    assert manifest["status"] == (
        "completed_provisional"
    )

    service = AnomalyService()
    service.root = output

    result = service.quality()

    assert result["total"] == 1

    assert result["rows"][0][
        "final_anomaly"
    ] == "A08"