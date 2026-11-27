
from pathlib import Path

import pandas as pd
import pytest
import yaml

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.anomalies.artifacts import (
    AnomalyArtifactStore,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.product_intelligence.product_source import (
    ProductSourceAdapter,
    ProductSourceUnavailable,
)

from app.pipeline.product_intelligence.engine import (
    ProductIntelligenceEngine,
)


@pytest.fixture
def workspace(tmp_path):

    root = tmp_path / "outputs"

    config_dir = tmp_path / "config"

    config_dir.mkdir()

    pipeline_path = (
        config_dir / "pipeline.yaml"
    )

    anomalies_path = (
        config_dir / "anomalies.yaml"
    )

    features_path = (
        config_dir / "features.yaml"
    )

    pipeline_path.write_text(

        yaml.safe_dump({

            "contracts_confirmed":
                False,
        }),

        encoding="utf-8",
    )

    anomalies_path.write_text(

        yaml.safe_dump({

            "source_contracts": {

                "stockouts_confirmed":
                    False,
            },

            "stockouts": {

                "contracts_confirmed":
                    False,
            },

            "release": {

                "stockout_coverage_confirmed":
                    False,
            },
        }),

        encoding="utf-8",
    )

    features_path.write_text(

        yaml.safe_dump({

            "lifecycle": {

                "master_availability_confirmed":
                    False,
            },

            "release": {

                "historical_availability_confirmed":
                    False,
            },
        }),

        encoding="utf-8",
    )

    master = pd.DataFrame({

        "SKU_ID": ["A"],

        "Product_Family": ["Brakes"],

        "Launch_Date": ["2020-01-01"],

        "EOL_Date": ["2027-01-01"],

        "Predecessor_SKU": [None],
    })

    unresolved = pd.DataFrame({

        "SKU_ID": pd.Series(
            dtype="string"
        ),

        "_lifecycle_status": pd.Series(
            dtype="string"
        ),
    })

    cleaning_store = ArtifactStore(

        root,

        "cleaning",
    )

    cleaning_store.write_parquet(

        "clean/sku_master_clean.parquet",

        master,
    )

    cleaning_store.write_parquet(

        "clean/unresolved_records.parquet",

        unresolved,
    )

    cleaning = cleaning_store.publish({

        "run_id": "cleaning",

        "stage": "WS1",

        "status": "completed_provisional",

        "ready_for_forecasting": False,

        "configuration_fingerprints": {

            "pipeline":
                fingerprint_file(
                    pipeline_path
                ),
        },

        "source_fingerprints": {},

        "blockers": [],
    })

    history = pd.DataFrame({

        "Date": pd.date_range(

            "2025-01-01",

            periods=22,

            freq="MS",
        ),

        "SKU_ID": "A",

        "Region": "India",

        "Units_Observed": 100.0,

        "Demand_Unconstrained": 100.0,

        "Demand_Adjustment": 0.0,

        "demand_method": "observed_proxy",

        "row_status": "observed",

        "stockout_accounting_status": None,

        "stockout_detected": None,

        "stockout_shipped": None,

        "stockout_backordered": None,

        "stockout_lost_sales": None,

        "stockout_carried_in": None,

        "requested_demand": None,

        "final_anomaly": "none",
    })

    accounting = pd.DataFrame({

        "Date":
            pd.Series(
                dtype="datetime64[ns]"
            ),

        "SKU_ID":
            pd.Series(
                dtype="string"
            ),

        "Region":
            pd.Series(
                dtype="string"
            ),
    })

    anomaly_store = AnomalyArtifactStore(

        root,

        "anomalies",
    )

    anomaly_store.write_frame(

        "clean/demand_unconstrained.parquet",

        history,
    )

    anomaly_store.write_frame(

        "reports/stockout_report.parquet",

        accounting,
    )

    anomalies = anomaly_store.publish({

        "run_id": "anomalies",

        "stage": "WS2",

        "status": "completed_provisional",

        "ready_for_features": False,

        "upstream_run_id": "cleaning",

        "configuration_fingerprint":
            fingerprint_file(
                anomalies_path
            ),

        "blockers": [],
    })

    adapter = ProductSourceAdapter(

        root=root,

        pipeline_path=pipeline_path,

        anomalies_path=anomalies_path,

        features_path=features_path,
    )

    return {

        "root": root,

        "adapter": adapter,

        "cleaning": cleaning,

        "anomalies": anomalies,

        "pipeline_path": pipeline_path,

        "anomalies_path": anomalies_path,

        "features_path": features_path,

        "anomaly_store": anomaly_store,
    }


def test_verified_source_loading(workspace):

    context = workspace["adapter"].load(

        allow_provisional=True,
    )

    assert len(context["master"]) == 1

    assert len(context["history"]) == 22

    assert context["as_of"] == (
        pd.Timestamp("2026-10-01")
    )

    assert context["provenance"][
        "demand_run_id"
    ] == "anomalies"


def test_explicit_provisional_authorization(
    workspace,
):

    with pytest.raises(

        ProductSourceUnavailable,

        match="provisional authorization",
    ):

        workspace["adapter"].load()


def test_unconfirmed_contracts_preserved(
    workspace,
):

    context = workspace["adapter"].load(

        allow_provisional=True,
    )

    config = context["configuration"]

    assert not config[
        "master_contracts_confirmed"
    ]

    assert not config[
        "stockout_contracts_confirmed"
    ]

    assert not config[
        "stockout_coverage_confirmed"
    ]


def test_optional_forecast_absence(workspace):

    adapter = workspace["adapter"]

    context = adapter.load(

        allow_provisional=True,
    )

    forecast = adapter.forecast_context(
        context
    )

    assert not forecast["available"]


def test_stale_run(workspace):

    with pytest.raises(

        ProductSourceUnavailable,

        match="Demand run changed",
    ):

        workspace["adapter"].load(

            run_id="older",

            allow_provisional=True,
        )


def test_configuration_tampering(workspace):

    path = workspace["pipeline_path"]

    path.write_text(

        "contracts_confirmed: true\n",

        encoding="utf-8",
    )

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        workspace["adapter"].load(

            allow_provisional=True,
        )


def test_artifact_tampering(workspace):

    metadata = workspace["anomalies"][
        "artifacts"
    ][
        "clean/demand_unconstrained.parquet"
    ]

    path = workspace["root"] / metadata[
        "path"
    ]

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        workspace["adapter"].load(

            allow_provisional=True,
        )


def test_source_lineage_rejection(workspace):

    manifest = {

        **workspace["anomalies"],

        "upstream_run_id":
            "incorrect_cleaning",
    }

    workspace["anomaly_store"].publish(
        manifest
    )

    with pytest.raises(

        ProductSourceUnavailable,

        match="lineage mismatch",
    ):

        workspace["adapter"].load(

            allow_provisional=True,
        )


def test_source_revalidation(workspace):

    adapter = workspace["adapter"]

    context = adapter.load(

        allow_provisional=True,
    )

    assert adapter.revalidate(
        context
    )


def test_revalidation_detects_changes(workspace):

    adapter = workspace["adapter"]

    context = adapter.load(

        allow_provisional=True,
    )

    metadata = workspace["anomalies"][
        "artifacts"
    ][
        "reports/stockout_report.parquet"
    ]

    path = workspace["root"] / metadata[
        "path"
    ]

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        adapter.revalidate(context)


def test_missing_workspace(tmp_path):

    adapter = ProductSourceAdapter(

        root=tmp_path / "empty"
    )

    with pytest.raises(

        ProductSourceUnavailable,

        match="Complete WS1 and WS2",
    ):

        adapter.load(

            allow_provisional=True
        )


def test_artifact_row_limit(workspace):

    adapter = workspace["adapter"]

    adapter.config = {

        "limits": {

            "maximum_history_rows": 10,
        },
    }

    with pytest.raises(

        ValueError,

        match="row limit",
    ):

        adapter.load(

            allow_provisional=True,
        )


def test_artifact_to_engine_integration(
    workspace,
):

    adapter = workspace["adapter"]

    context = adapter.load(

        allow_provisional=True,
    )

    result = ProductIntelligenceEngine().run(

        master=context["master"],

        history=context["history"],

        as_of=context["as_of"],

        unresolved=context["unresolved"],

        master_contracts_confirmed=

            context["configuration"][
                "master_contracts_confirmed"
            ],
    )

    assert result["summary"][
        "master_products"
    ] == 1

    assert result["summary"][
        "verified_master_products"
    ] == 0

    assert result["summary"][
        "represented_series"
    ] == 1

    assert adapter.revalidate(
        context
    )
