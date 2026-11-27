
import pandas as pd
import pytest

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceRegistry,
    ExceptionSourceUnavailable,
    ExceptionSourceIntegrityError,
)

from app.pipeline.exceptions.adapter_base import (
    ExceptionAdapter,
    optional_number,
    optional_text,
    strict_flag,
    measurement,
    record_reference,
)


@pytest.fixture
def workspace(tmp_path):

    store = ArtifactStore(
        tmp_path,
        "test-source",
    )

    frame = pd.DataFrame({

        "SKU_ID": ["A", "B"],

        "Region": ["India", "Europe"],

        "Demand_Adjustment": [60.0, None],
    })

    name = "reports/evidence.parquet"

    store.write_parquet(
        name,
        frame,
    )

    manifest = {

        "run_id": "test-source",

        "status": "completed_provisional",

        "ready_for_production": False,

        "artifacts": store.artifacts.copy(),
    }

    return tmp_path, manifest, name


def load(
    workspace,
    registry=None,
    **kwargs,
):

    root, manifest, name = workspace

    registry = (
        registry

        or ExceptionSourceRegistry(
            allow_provisional=True
        )
    )

    frame, artifact = registry.read(

        source="stockout",

        root=root,

        manifest=manifest,

        name=name,

        **kwargs,
    )

    return registry, frame, artifact


def test_verified_artifact_read(workspace):

    registry, frame, artifact = load(
        workspace
    )

    assert len(frame) == 2

    assert artifact.rows == 2

    assert artifact.provisional

    assert registry.revalidate()


def test_provisional_gate(workspace):

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        load(

            workspace,

            ExceptionSourceRegistry(),
        )


def test_missing_manifest(workspace):

    root, _, name = workspace

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        load((root, None, name))


def test_incomplete_source(workspace):

    root, manifest, name = workspace

    manifest["status"] = "failed"

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        load((root, manifest, name))


def test_missing_artifact(workspace):

    root, manifest, _ = workspace

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        load((
            root,
            manifest,
            "missing.parquet",
        ))


def test_missing_required_column(workspace):

    with pytest.raises(
        ExceptionSourceIntegrityError,
        match="Missing source columns",
    ):

        load(

            workspace,

            required_columns=[
                "UNKNOWN_COLUMN"
            ],
        )


def test_row_limit(workspace):

    with pytest.raises(
        ExceptionSourceIntegrityError,
        match="row limit",
    ):

        load(
            workspace,
            maximum_rows=1,
        )


def test_manifest_row_count_mismatch(
    workspace,
):

    root, manifest, name = workspace

    manifest["artifacts"][name]["rows"] = 999

    with pytest.raises(
        ExceptionSourceIntegrityError,
        match="row count",
    ):

        load(workspace)


def test_artifact_tampering(workspace):

    root, manifest, name = workspace

    path = root / manifest[
        "artifacts"
    ][name]["path"]

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        load(workspace)


def test_revalidation_tampering(workspace):

    registry, _, artifact = load(
        workspace
    )

    with artifact.path.open("ab") as file:

        file.write(b"modified")

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        registry.revalidate()


def test_inventory(workspace):

    registry, _, artifact = load(
        workspace
    )

    inventory = registry.inventory()

    assert len(inventory) == 1

    assert inventory[0]["sha256"] == (
        artifact.sha256
    )

    assert inventory[0]["rows"] == 2


def test_provisional_evidence_preserved(
    workspace,
):

    registry, _, artifact = load(
        workspace
    )

    evidence = registry.evidence(

        artifact,

        "A:India",

        business_evidence_verified=True,
    )

    assert evidence.status.value == (
        "provisional"
    )


def test_unregistered_evidence_rejected(
    workspace,
):

    _, _, artifact = load(
        workspace
    )

    registry = ExceptionSourceRegistry(
        allow_provisional=True
    )

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        registry.evidence(
            artifact,
            "A:India",
        )


def test_complete_source_not_automatically_verified(
    workspace,
):

    _, manifest, _ = workspace

    manifest["status"] = "completed"

    manifest["ready_for_production"] = True

    registry, _, artifact = load(
        workspace
    )

    evidence = registry.evidence(
        artifact,
        "A:India",
    )

    assert evidence.status.value == (
        "unverified"
    )


def test_business_verified_evidence(
    workspace,
):

    _, manifest, _ = workspace

    manifest["status"] = "completed"

    manifest["ready_for_production"] = True

    registry, _, artifact = load(
        workspace
    )

    evidence = registry.evidence(

        artifact,

        "A:India",

        business_evidence_verified=True,
    )

    assert evidence.status.value == (
        "verified"
    )


@pytest.mark.parametrize(
    "value",
    [None, float("nan"), pd.NA],
)
def test_unknown_number_preserved(value):

    assert optional_number(value) is None


@pytest.mark.parametrize(
    "value",
    [float("inf"), float("-inf")],
)
def test_nonfinite_number_rejected(value):

    with pytest.raises(ValueError):

        optional_number(value)


def test_negative_measurement_preserved():

    result = measurement(

        "demand_adjustment",

        -60,
    )

    assert result.value == -60


def test_missing_measurement_omitted():

    assert measurement(

        "lost_sales",

        None,

    ) is None


def test_string_boolean():

    assert strict_flag("False") is False

    assert strict_flag("True") is True

    assert strict_flag(None) is None


def test_invalid_boolean():

    with pytest.raises(ValueError):

        strict_flag("invalid")


def test_blank_optional_text():

    assert optional_text("   ") is None


def test_record_reference_deterministic():

    assert record_reference(

        sku="A",

        region="India",

    ) == record_reference(

        region="India",

        sku="A",
    )


def test_adapter_build(workspace):

    registry, _, artifact = load(
        workspace
    )

    adapter = ExceptionAdapter(
        registry,
        artifact,
    )

    result = adapter.build(

        signal="confirmed_stockout",

        title="Stockout evidence",

        description="Synthetic accounting signal",

        recommended_review="Inspect accounting",

        reference=record_reference(
            sku="A",
            region="India",
        ),

        sku="A",

        region="India",

        period_start="2026-10-01",

        severity="medium",

        impacts=(

            measurement(
                "demand_adjustment",
                60,
            ),

            measurement(
                "lost_sales",
                None,
            ),
        ),
    )

    assert result.scope.sku == "A"

    assert len(result.impacts) == 1

    assert result.impacts[0].value == 60

    assert not result.automatic_action
