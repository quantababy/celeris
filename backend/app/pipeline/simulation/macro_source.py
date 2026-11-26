
from pathlib import Path

import yaml

from app.core.config import settings

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)

from app.pipeline.ingestion.reader import (
    CSVReader,
)

from app.pipeline.drivers.availability import (
    MacroVintageStore,
)


class MacroSourceAdapter:

    REQUIRED = {
        "Date",
        "Indicator",
        "Value",
        "Available_Date",
        "Kind",
    }

    OPTIONAL = {
        "Scenario",
    }

    def __init__(
        self,
        raw_dir=None,
        features_path=None,
        drivers_path=None,
    ):

        self.raw_dir = Path(
            raw_dir or settings.RAW_DIR
        )

        self.features_path = Path(
            features_path
            or settings.BASE_DIR
            / "config"
            / "features.yaml"
        )

        self.drivers_path = Path(
            drivers_path
            or settings.BASE_DIR
            / "config"
            / "drivers.yaml"
        )

    @staticmethod
    def read_config(path, metadata):

        if metadata is None:
            raise ValueError(
                "Verified configuration fingerprint required"
            )

        verify_fingerprint(
            path,
            metadata,
        )

        result = yaml.safe_load(
            path.read_text(
                encoding="utf-8"
            )
        )

        verify_fingerprint(
            path,
            metadata,
        )

        if not isinstance(result, dict):
            raise ValueError(
                "Invalid macro configuration"
            )

        return result

    def load(
        self,
        cleaning,
        features,
    ):

        fingerprints = features.get(
            "configuration_fingerprints",
            {},
        )

        feature_config = self.read_config(

            self.features_path,

            fingerprints.get("features"),
        )

        driver_config = self.read_config(

            self.drivers_path,

            fingerprints.get("drivers"),
        )

        availability = driver_config.get(
            "availability", {}
        )

        if not availability.get(
            "contracts_confirmed", False
        ):

            raise ValueError(
                "Macro source contracts unconfirmed"
            )

        if not availability.get(
            "allow_projections", False
        ):

            raise ValueError(
                "Macro projections not authorized"
            )

        source_config = feature_config.get(
            "sources", {}
        )

        source = source_config.get(
            "macro_source",
            "macro",
        )

        metadata = cleaning.get(
            "source_fingerprints", {}
        ).get(source)

        if metadata is None:

            raise ValueError(
                "Verified macro source unavailable"
            )

        path = safe_path(

            self.raw_dir,

            metadata["filename"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        raw = CSVReader().read(
            path
        ).dataframe

        verify_fingerprint(
            path,
            metadata,
        )

        mapping = source_config.get(
            "macro_columns",
            {},
        )

        columns = {}

        for canonical in sorted(
            self.REQUIRED | self.OPTIONAL
        ):

            original = mapping.get(
                canonical,
                canonical,
            )

            if original not in raw.columns:

                if canonical in self.REQUIRED:

                    raise ValueError(
                        f"Missing macro column: {original}"
                    )

                continue

            columns[canonical] = raw[original]

        import pandas as pd

        frame = pd.DataFrame(columns)

        normalized = MacroVintageStore.prepare(
            frame
        )

        return {
            "data": normalized,

            "driver_config":
                driver_config,

            "feature_config":
                feature_config,

            "source_fingerprint":
                metadata,

            "configuration_fingerprints": {
                "features":
                    fingerprints["features"],

                "drivers":
                    fingerprints["drivers"],
            },
        }
