
import numpy as np
import pandas as pd
import pytest

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.anomalies.artifacts import (
    AnomalyArtifactStore,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.features.runner import (
    FeatureRunner,
)

from app.pipeline.features.artifacts import (
    read_feature_manifest,
)

from app.services.feature_service import (
    FeatureService,
)


@pytest.fixture
def workspace(tmp_path):

    raw = tmp_path / "raw"
    raw.mkdir()

    output = tmp_path / "outputs"

    return raw, output


def make_upstream(raw, output):

    dates = pd.date_range(
        "2019-01-01",
        periods=94,
        freq="MS",
    )

    history = pd.concat([
        pd.DataFrame({
            "Date": dates,
            "SKU_ID": sku,
            "Region": "India",

            "Demand_Unconstrained": (
                np.arange(94) + base
            ),

            "demand_method": "observed_proxy",
            "row_status": "observed",
        })

        for sku, base in [
            ("A", 100),
            ("B", 200),
            ("C", 300),
        ]

    ], ignore_index=True)

    master = pd.DataFrame({
        "SKU_ID": ["A", "B", "C"],

        "Launch_Date": [
            "2019-01-01"
        ] * 3,

        "Product_Family": [
            "Brakes"
        ] * 3,
    })

    keys = pd.DataFrame([
        {
            "Date": date,
            "SKU_ID": sku,
            "Region": "India",
        }

        for sku in ["A", "B", "C"]

        for date in pd.date_range(
            "2026-11-01",
            periods=19,
            freq="MS",
        )
    ])

    keys.to_csv(
        raw / "test.csv",
        index=False,
    )

    cleaning = ArtifactStore(
        output,
        "fixture_ws1",
    )

    cleaning.write_parquet(
        "clean/sku_master_clean.parquet",
        master,
    )

    cleaning.publish({
        "run_id": "fixture_ws1",
        "stage": "WS1",
        "status": "completed_provisional",

        "source_fingerprints": {
            "test": fingerprint_file(
                raw / "test.csv"
            ),
        },
    })

    anomalies = AnomalyArtifactStore(
        output,
        "fixture_ws2",
    )

    anomalies.write_frame(
        "clean/demand_unconstrained.parquet",
        history,
    )

    anomalies.publish({
        "run_id": "fixture_ws2",
        "stage": "WS2",

        "upstream_run_id": "fixture_ws1",

        "status": "completed_provisional",

        "ready_for_features": False,
    })


def test_missing_upstream(workspace):

    raw, output = workspace

    result = FeatureRunner(
        raw_dir=raw,
        output_dir=output,
    ).run()

    assert result["status"] == (
        "awaiting_upstream"
    )

    assert not result["ready_for_training"]

    assert not result["artifacts"]


@pytest.fixture
def completed_run(workspace):

    raw, output = workspace

    make_upstream(raw, output)

    manifest = FeatureRunner(
        raw_dir=raw,
        output_dir=output,
    ).run()

    assert manifest["status"] == (
        "completed_provisional"
    ), manifest["blockers"]

    return output, manifest


def test_complete_feature_pipeline(completed_run):

    output, manifest = completed_run

    summary = manifest["summary"]

    assert summary["training_rows"] > 0

    assert summary["training_partitions"] > 1

    assert summary["inference_rows"] == 57

    assert summary["feature_count"] == 146

    assert len(
        summary["backtest_folds"]
    ) == 5

    assert not manifest["ready_for_training"]


def test_training_partition_integrity(completed_run):

    output, manifest = completed_run

    parts = []

    for name, metadata in manifest[
        "artifacts"
    ].items():

        if name.startswith(
            "features/origin_features/"
        ):

            parts.append(
                pd.read_parquet(
                    output / metadata["path"]
                )
            )

    result = pd.concat(
        parts,
        ignore_index=True,
    )

    assert len(result) == (
        manifest["summary"]["training_rows"]
    )

    assert not result.duplicated([
        "Origin",
        "SKU_ID",
        "Region",
        "Horizon",
    ]).any()

    assert result["Target"].notna().all()

    assert result[
        "Target_Available_Date"
    ].le(
        pd.Timestamp("2026-10-01")
    ).all()


def test_evaluation_labels_separate(completed_run):

    output, manifest = completed_run

    artifacts = manifest["artifacts"]

    for fold in manifest["summary"][
        "backtest_folds"
    ]:

        origin = fold["origin"]

        prefix = (
            f"features/backtests/{origin}"
        )

        X = pd.read_parquet(
            output / artifacts[
                f"{prefix}/inference.parquet"
            ]["path"]
        )

        y = pd.read_parquet(
            output / artifacts[
                f"{prefix}/labels.parquet"
            ]["path"]
        )

        assert "Actual" not in X

        assert "Target" not in X

        assert "Actual" in y

        assert len(X) == len(y)


def test_manifest_persistence(completed_run):

    output, manifest = completed_run

    result = read_feature_manifest(output)

    assert result["run_id"] == (
        manifest["run_id"]
    )


def test_feature_registry_service(completed_run):

    output, manifest = completed_run

    service = FeatureService()

    service.root = output

    result = service.registry(
        manifest["run_id"]
    )

    assert result["feature_count"] == 146


def test_source_tampering(workspace):

    raw, output = workspace

    make_upstream(raw, output)

    with (raw / "test.csv").open(
        "a",
        encoding="utf-8",
    ) as file:

        file.write("\n")

    result = FeatureRunner(
        raw_dir=raw,
        output_dir=output,
    ).run()

    assert result["status"] == "failed"
