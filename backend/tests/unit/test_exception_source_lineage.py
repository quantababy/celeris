
from copy import deepcopy

import pytest

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.exceptions.source_lineage import (
    ExceptionLineageValidator,
    ExceptionConfigurationVerifier,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceUnavailable,
    ExceptionSourceIntegrityError,
)


def manifests():

    return {

        "cleaning": {

            "run_id": "cleaning",

            "status": "completed_provisional",
        },

        "anomalies": {

            "run_id": "anomalies",

            "status": "completed_provisional",

            "upstream_run_id": "cleaning",
        },

        "features": {

            "run_id": "features",

            "status": "completed_provisional",

            "upstream_run_id": "anomalies",

            "cleaning_run_id": "cleaning",
        },

        "backtesting": {

            "run_id": "backtesting",

            "status": "completed_provisional",

            "upstream_run_id": "features",
        },

        "forecasting": {

            "run_id": "forecasting",

            "status": "completed_provisional",

            "upstream_runs": {

                "cleaning": "cleaning",

                "anomalies": "anomalies",

                "features": "features",

                "backtesting": "backtesting",
            },
        },
    }


def product(**changes):

    return {

        "run_id": "product",

        "status": "completed_provisional",

        "provenance": {

            "cleaning_run_id": "cleaning",

            "demand_run_id": "anomalies",
        },

        "forecast_status": {

            "available": False,
        },

        **changes,
    }


def plan(**changes):

    return {

        "plan_id": "plan-a",

        "status": "completed",

        "source": {

            "kind": "baseline",

            "baseline_run_id": "forecasting",
        },

        **changes,
    }


def test_complete_lineage():

    result = ExceptionLineageValidator(
        manifests()
    ).forecasting()

    assert result["run_id"] == (
        "forecasting"
    )


@pytest.mark.parametrize(

    "stage",

    [
        "cleaning",
        "anomalies",
        "features",
        "backtesting",
        "forecasting",
    ],
)
def test_missing_dependency(stage):

    data = manifests()

    data[stage] = None

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            data
        ).forecasting()


def test_incomplete_cleaning():

    data = manifests()

    data["cleaning"]["status"] = (
        "failed"
    )

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            data
        ).cleaning()


def test_invalid_run_identifier():

    data = manifests()

    data["cleaning"]["run_id"] = ""

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        ExceptionLineageValidator(
            data
        ).cleaning()


def test_stale_anomalies():

    data = manifests()

    data["anomalies"][
        "upstream_run_id"
    ] = "older_cleaning"

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            data
        ).anomalies()


def test_missing_anomaly_lineage():

    data = manifests()

    del data["anomalies"][
        "upstream_run_id"
    ]

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        ExceptionLineageValidator(
            data
        ).anomalies()


def test_stale_feature_cleaning():

    data = manifests()

    data["features"][
        "cleaning_run_id"
    ] = "older_cleaning"

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            data
        ).features()


def test_stale_backtesting():

    data = manifests()

    data["backtesting"][
        "upstream_run_id"
    ] = "older_features"

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            data
        ).backtesting()


@pytest.mark.parametrize(

    "stage",

    [
        "cleaning",
        "anomalies",
        "features",
        "backtesting",
    ],
)
def test_stale_forecast_dependency(stage):

    data = manifests()

    data["forecasting"][
        "upstream_runs"
    ][stage] = "older_run"

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            data
        ).forecasting()


def test_historical_product_lineage():

    validator = ExceptionLineageValidator(
        manifests()
    )

    result = validator.product_intelligence(
        product()
    )

    assert result["run_id"] == "product"


def test_stale_product_lineage():

    manifest = product()

    manifest["provenance"][
        "demand_run_id"
    ] = "older_anomalies"

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            manifests()
        ).product_intelligence(
            manifest
        )


def test_enriched_product_lineage():

    manifest = product()

    manifest["provenance"].update({

        "feature_run_id": "features",

        "backtest_run_id": "backtesting",

        "forecast_run_id": "forecasting",
    })

    manifest["forecast_status"] = {

        "available": True,

        "run_id": "forecasting",
    }

    result = ExceptionLineageValidator(
        manifests()
    ).product_intelligence(
        manifest
    )

    assert result["forecast_status"][
        "available"
    ]


def test_missing_product_forecast_provenance():

    manifest = product(

        forecast_status={

            "available": True,

            "run_id": "forecasting",
        }
    )

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        ExceptionLineageValidator(
            manifests()
        ).product_intelligence(
            manifest
        )


def test_procurement_lineage():

    result = ExceptionLineageValidator(
        manifests()
    ).procurement(

        plan(),

        "plan-a",
    )

    assert result["plan_id"] == "plan-a"


def test_procurement_stale_baseline():

    manifest = plan()

    manifest["source"][
        "baseline_run_id"
    ] = "older_forecast"

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            manifests()
        ).procurement(

            manifest,

            "plan-a",
        )


def test_procurement_plan_mismatch():

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        ExceptionLineageValidator(
            manifests()
        ).procurement(

            plan(),

            "plan-b",
        )


def test_manifest_snapshot():

    validator = ExceptionLineageValidator(
        manifests()
    )

    snapshot = validator.snapshot()

    assert len(snapshot) == 5

    assert len(

        snapshot["cleaning"][
            "manifest_sha256"
        ]

    ) == 64


def test_manifest_snapshot_immutable():

    data = manifests()

    validator = ExceptionLineageValidator(
        data
    )

    data["cleaning"]["run_id"] = "changed"

    assert validator.cleaning()[
        "run_id"
    ] == "cleaning"


def test_unchanged_lineage_revalidated():

    data = manifests()

    validator = ExceptionLineageValidator(
        data
    )

    assert validator.revalidate(
        deepcopy(data)
    )


def test_changed_manifest_rejected():

    data = manifests()

    validator = ExceptionLineageValidator(
        data
    )

    data["cleaning"]["summary"] = {

        "changed": True,
    }

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        validator.revalidate(data)


@pytest.fixture
def configuration_workspace(tmp_path):

    names = [

        "pipeline",

        "cleaning",

        "labels",

        "anomalies",

        "features",

        "drivers",

        "forecasting",

        "product_intelligence",

        "procurement",
    ]

    fingerprints = {}

    for name in names:

        path = tmp_path / f"{name}.yaml"

        path.write_text(

            f"name: {name}\n",

            encoding="utf-8",
        )

        fingerprints[name] = (
            fingerprint_file(path)
        )

    return tmp_path, fingerprints


def test_configuration_verification(
    configuration_workspace,
):

    root, hashes = configuration_workspace

    verifier = ExceptionConfigurationVerifier(
        root
    )

    verifier.verify_manifest(

        "cleaning",

        {
            "configuration_fingerprints":
                hashes,
        },
    )

    assert len(
        verifier.inventory()
    ) == 3

    assert verifier.revalidate()


def test_single_configuration_verification(
    configuration_workspace,
):

    root, hashes = configuration_workspace

    verifier = ExceptionConfigurationVerifier(
        root
    )

    verifier.verify_manifest(

        "anomalies",

        {
            "configuration_fingerprint":
                hashes["anomalies"],
        },
    )

    assert "anomalies" in (
        verifier.inventory()
    )


def test_missing_configuration_fingerprint(
    configuration_workspace,
):

    root, _ = configuration_workspace

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        ExceptionConfigurationVerifier(
            root
        ).verify_manifest(

            "cleaning",

            {},
        )


def test_changed_configuration_rejected(
    configuration_workspace,
):

    root, hashes = configuration_workspace

    verifier = ExceptionConfigurationVerifier(
        root
    )

    verifier.verify(

        "cleaning",

        hashes["cleaning"],
    )

    (
        root / "cleaning.yaml"
    ).write_text(

        "changed: true\n",

        encoding="utf-8",
    )

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        verifier.revalidate()


def test_configuration_override(
    configuration_workspace,
):

    root, hashes = configuration_workspace

    verifier = ExceptionConfigurationVerifier(

        root / "unavailable",

        overrides={

            "cleaning":
                root / "cleaning.yaml",
        },
    )

    verifier.verify(

        "cleaning",

        hashes["cleaning"],
    )

    assert verifier.revalidate()
