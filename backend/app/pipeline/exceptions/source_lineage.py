
from copy import deepcopy

from app.pipeline.exceptions.identity import (
    stable_hash,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceUnavailable,
    ExceptionSourceIntegrityError,
    USABLE_STATUSES,
)


class ExceptionLineageValidator:

    def __init__(self, manifests):

        self.manifests = deepcopy(
            manifests
        )

    def require(self, stage):

        manifest = self.manifests.get(
            stage
        )

        if not isinstance(manifest, dict):

            raise ExceptionSourceUnavailable(
                f"{stage} manifest unavailable"
            )

        if manifest.get(
            "status"
        ) not in USABLE_STATUSES:

            raise ExceptionSourceUnavailable(
                f"{stage} analytical run incomplete"
            )

        identifier = manifest.get(
            "run_id"
        )

        if (
            not isinstance(identifier, str)
            or not identifier.strip()
        ):

            raise ExceptionSourceIntegrityError(
                f"Invalid {stage} run identifier"
            )

        return manifest

    @staticmethod
    def match(
        observed,
        expected,
        dependency,
    ):

        if observed is None:

            raise ExceptionSourceIntegrityError(
                f"Missing lineage reference: "
                f"{dependency}"
            )

        if observed != expected:

            raise ExceptionSourceUnavailable(
                f"Stale or incompatible lineage: "
                f"{dependency}"
            )

    def cleaning(self):

        return self.require(
            "cleaning"
        )

    def anomalies(self):

        cleaning = self.cleaning()

        anomalies = self.require(
            "anomalies"
        )

        self.match(

            anomalies.get(
                "upstream_run_id"
            ),

            cleaning["run_id"],

            "anomalies -> cleaning",
        )

        return anomalies

    def features(self):

        cleaning = self.cleaning()

        anomalies = self.anomalies()

        features = self.require(
            "features"
        )

        self.match(

            features.get(
                "upstream_run_id"
            ),

            anomalies["run_id"],

            "features -> anomalies",
        )

        self.match(

            features.get(
                "cleaning_run_id"
            ),

            cleaning["run_id"],

            "features -> cleaning",
        )

        return features

    def backtesting(self):

        features = self.features()

        backtests = self.require(
            "backtesting"
        )

        self.match(

            backtests.get(
                "upstream_run_id"
            ),

            features["run_id"],

            "backtesting -> features",
        )

        return backtests

    def forecasting(self):

        required = {

            "cleaning":
                self.cleaning(),

            "anomalies":
                self.anomalies(),

            "features":
                self.features(),

            "backtesting":
                self.backtesting(),
        }

        forecast = self.require(
            "forecasting"
        )

        upstream = forecast.get(
            "upstream_runs"
        )

        if not isinstance(upstream, dict):

            raise ExceptionSourceIntegrityError(
                "Missing forecast upstream lineage"
            )

        for stage, manifest in required.items():

            self.match(

                upstream.get(stage),

                manifest["run_id"],

                f"forecasting -> {stage}",
            )

        return forecast

    def product_intelligence(
        self,
        manifest,
    ):

        if not isinstance(manifest, dict):

            raise ExceptionSourceUnavailable(
                "Product intelligence unavailable"
            )

        if manifest.get(
            "status"
        ) not in USABLE_STATUSES:

            raise ExceptionSourceUnavailable(
                "Product intelligence incomplete"
            )

        provenance = manifest.get(
            "provenance"
        )

        if not isinstance(provenance, dict):

            raise ExceptionSourceIntegrityError(
                "Missing product intelligence provenance"
            )

        cleaning = self.cleaning()

        anomalies = self.anomalies()

        self.match(

            provenance.get(
                "cleaning_run_id"
            ),

            cleaning["run_id"],

            "product intelligence -> cleaning",
        )

        self.match(

            provenance.get(
                "demand_run_id"
            ),

            anomalies["run_id"],

            "product intelligence -> anomalies",
        )

        references = {

            "features":
                "feature_run_id",

            "backtesting":
                "backtest_run_id",

            "forecasting":
                "forecast_run_id",
        }

        validators = {

            "features":
                self.features,

            "backtesting":
                self.backtesting,

            "forecasting":
                self.forecasting,
        }

        for stage, field in references.items():

            expected = provenance.get(
                field
            )

            if expected is None:
                continue

            current = validators[stage]()

            self.match(

                expected,

                current["run_id"],

                f"product intelligence -> {stage}",
            )

        forecast_status = manifest.get(
            "forecast_status", {}
        )

        if forecast_status.get(
            "available"
        ) is True:

            if not provenance.get(
                "forecast_run_id"
            ):

                raise ExceptionSourceIntegrityError(
                    "Forecast-enriched product report "
                    "lacks forecast provenance"
                )

            self.match(

                forecast_status.get("run_id"),

                provenance["forecast_run_id"],

                "product forecast enrichment",
            )

        return manifest

    def procurement(
        self,
        manifest,
        selected_plan_id,
    ):

        if not isinstance(manifest, dict):

            raise ExceptionSourceUnavailable(
                "Selected procurement plan unavailable"
            )

        if manifest.get("status") != "completed":

            raise ExceptionSourceUnavailable(
                "Procurement plan incomplete"
            )

        self.match(

            manifest.get("plan_id"),

            selected_plan_id,

            "selected procurement plan",
        )

        source = manifest.get("source")

        if not isinstance(source, dict):

            raise ExceptionSourceIntegrityError(
                "Missing procurement source provenance"
            )

        forecast = self.forecasting()

        self.match(

            source.get("baseline_run_id"),

            forecast["run_id"],

            "procurement -> forecasting",
        )

        return manifest

    def snapshot(self):

        return {

            stage: (

                {

                    "run_id":
                        manifest.get("run_id"),

                    "status":
                        manifest.get("status"),

                    "manifest_sha256":
                        stable_hash(manifest),
                }

                if manifest is not None

                else None
            )

            for stage, manifest in (
                self.manifests.items()
            )
        }

    def revalidate(self, current):

        if stable_hash(
            self.manifests
        ) != stable_hash(
            current
        ):

            raise ExceptionSourceIntegrityError(
                "Upstream manifests changed "
                "during exception collection"
            )

        return True

from pathlib import Path

from app.pipeline.anomalies.contracts import (
    verify_fingerprint,
)


CONFIGURATION_CONTRACTS = {

    "cleaning": (
        "pipeline",
        "cleaning",
        "labels",
    ),

    "features": (
        "features",
        "drivers",
    ),

    "backtesting": (
        "forecasting",
        "features",
    ),

    "forecasting": (
        "forecasting",
        "features",
    ),
}


SINGLE_CONFIGURATION_CONTRACTS = {

    "anomalies":
        "anomalies",

    "product_intelligence":
        "product_intelligence",

    "procurement":
        "procurement",
}


class ExceptionConfigurationVerifier:

    def __init__(
        self,
        config_dir,
        overrides=None,
    ):

        self.config_dir = Path(
            config_dir
        )

        self.overrides = {

            key: Path(value)

            for key, value in (
                overrides or {}
            ).items()
        }

        self.verified = {}

    def path(self, name):

        return self.overrides.get(

            name,

            self.config_dir / (
                "label_map.yaml"
                if (
                    name == "labels"
                    and (self.config_dir / "label_map.yaml").is_file()
                )
                else f"{name}.yaml"
            ),
        )

    def verify(
        self,
        name,
        metadata,
    ):

        if not isinstance(metadata, dict):

            raise ExceptionSourceIntegrityError(
                f"Missing configuration fingerprint: "
                f"{name}"
            )

        path = self.path(name)

        try:

            verify_fingerprint(
                path,
                metadata,
            )

        except (
            ValueError,
            RuntimeError,
            OSError,
            KeyError,
        ) as error:

            raise ExceptionSourceIntegrityError(
                f"Configuration fingerprint "
                f"validation failed: {name}"
            ) from error

        previous = self.verified.get(
            name
        )

        if previous is not None:

            if previous["sha256"] != metadata["sha256"]:

                raise ExceptionSourceIntegrityError(
                    f"Conflicting configuration "
                    f"fingerprints: {name}"
                )

        self.verified[name] = deepcopy(
            metadata
        )

    def verify_manifest(
        self,
        stage,
        manifest,
    ):

        if stage in CONFIGURATION_CONTRACTS:

            fingerprints = manifest.get(
                "configuration_fingerprints"
            )

            if not isinstance(
                fingerprints,
                dict,
            ):

                raise ExceptionSourceIntegrityError(
                    f"Missing configuration "
                    f"fingerprints: {stage}"
                )

            for name in CONFIGURATION_CONTRACTS[
                stage
            ]:

                self.verify(

                    name,

                    fingerprints.get(name),
                )

        elif stage in SINGLE_CONFIGURATION_CONTRACTS:

            self.verify(

                SINGLE_CONFIGURATION_CONTRACTS[
                    stage
                ],

                manifest.get(
                    "configuration_fingerprint"
                ),
            )

        else:

            raise ValueError(
                f"Unknown configuration stage: "
                f"{stage}"
            )

    def revalidate(self):

        for name, metadata in list(
            self.verified.items()
        ):

            self.verify(
                name,
                metadata,
            )

        return True

    def inventory(self):

        return {

            name: {

                "sha256":
                    metadata["sha256"],

                "verified": True,
            }

            for name, metadata in sorted(
                self.verified.items()
            )
        }
