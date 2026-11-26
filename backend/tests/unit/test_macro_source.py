
import pandas as pd
import pytest
import yaml

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.simulation.macro_source import (
    MacroSourceAdapter,
)


@pytest.fixture
def workspace(tmp_path):

    raw = tmp_path / "raw"

    raw.mkdir()

    source = raw / "macro.csv"

    pd.DataFrame({

        "month": [
            "2026-10-01",
            "2026-11-01",
        ],

        "series": [
            "IPI",
            "IPI",
        ],

        "value": [
            100,
            110,
        ],

        "released": [
            "2026-10-01",
            "2026-10-31",
        ],

        "kind": [
            "actual",
            "projection",
        ],

    }).to_csv(
        source,
        index=False,
    )

    feature_path = (
        tmp_path / "features.yaml"
    )

    driver_path = (
        tmp_path / "drivers.yaml"
    )

    feature_path.write_text(

        yaml.safe_dump({

            "sources": {

                "macro_source":
                    "macro",

                "macro_columns": {

                    "Date": "month",

                    "Indicator": "series",

                    "Value": "value",

                    "Available_Date":
                        "released",

                    "Kind": "kind",
                },
            },
        }),

        encoding="utf-8",
    )

    driver_path.write_text(

        yaml.safe_dump({

            "indicators": ["ipi"],

            "availability": {

                "contracts_confirmed":
                    True,

                "allow_projections":
                    True,
            },
        }),

        encoding="utf-8",
    )

    cleaning = {

        "source_fingerprints": {

            "macro":
                fingerprint_file(source),
        },
    }

    features = {

        "configuration_fingerprints": {

            "features":
                fingerprint_file(
                    feature_path
                ),

            "drivers":
                fingerprint_file(
                    driver_path
                ),
        },
    }

    adapter = MacroSourceAdapter(

        raw_dir=raw,

        features_path=feature_path,

        drivers_path=driver_path,
    )

    return (
        adapter,
        cleaning,
        features,
        source,
        driver_path,
    )


def test_verified_source(workspace):

    adapter, cleaning, features, _, _ = (
        workspace
    )

    result = adapter.load(
        cleaning,
        features,
    )

    assert result["data"][
        "Indicator"
    ].tolist() == ["ipi", "ipi"]

    assert result["data"][
        "Value"
    ].tolist() == [100, 110]


def test_modified_source_rejected(workspace):

    adapter, cleaning, features, source, _ = (
        workspace
    )

    with source.open(
        "a",
        encoding="utf-8",
    ) as file:

        file.write("\n")

    with pytest.raises(ValueError):

        adapter.load(
            cleaning,
            features,
        )


def test_modified_config_rejected(workspace):

    adapter, cleaning, features, _, path = (
        workspace
    )

    with path.open(
        "a",
        encoding="utf-8",
    ) as file:

        file.write("\n# modified")

    with pytest.raises(ValueError):

        adapter.load(
            cleaning,
            features,
        )


def test_missing_source_rejected(workspace):

    adapter, _, features, _, _ = workspace

    with pytest.raises(
        ValueError,
        match="source unavailable",
    ):

        adapter.load(
            {},
            features,
        )


def test_unconfirmed_contract(workspace):

    adapter, cleaning, features, _, path = (
        workspace
    )

    config = yaml.safe_load(
        path.read_text(
            encoding="utf-8"
        )
    )

    config["availability"][
        "contracts_confirmed"
    ] = False

    path.write_text(

        yaml.safe_dump(config),

        encoding="utf-8",
    )

    features[
        "configuration_fingerprints"
    ]["drivers"] = fingerprint_file(
        path
    )

    with pytest.raises(
        ValueError,
        match="unconfirmed",
    ):

        adapter.load(
            cleaning,
            features,
        )
