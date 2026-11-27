
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)

from app.pipeline.exceptions.contracts import (
    Source,
    EvidenceReference,
    EvidenceStatus,
)


USABLE_STATUSES = {
    "completed",
    "completed_provisional",
}


class ExceptionSourceUnavailable(ValueError):
    pass


class ExceptionSourceIntegrityError(ValueError):
    pass


@dataclass(frozen=True)
class VerifiedArtifact:

    source: Source

    run_id: str

    name: str

    path: Path

    sha256: str

    rows: int

    provisional: bool


class ExceptionSourceRegistry:

    def __init__(
        self,
        allow_provisional=False,
    ):

        self.allow_provisional = (
            allow_provisional
        )

        self._artifacts = {}

    @staticmethod
    def is_provisional(manifest):

        return not (

            manifest.get("status") == "completed"

            and manifest.get(
                "ready_for_production",
                False,
            ) is True
        )

    def validate_manifest(
        self,
        manifest,
    ):

        if not isinstance(manifest, dict):

            raise ExceptionSourceUnavailable(
                "Source manifest unavailable"
            )

        if manifest.get(
            "status"
        ) not in USABLE_STATUSES:

            raise ExceptionSourceUnavailable(
                "Source analytical run incomplete"
            )

        run_id = manifest.get("run_id")

        if (
            not isinstance(run_id, str)
            or not run_id.strip()
        ):

            raise ExceptionSourceIntegrityError(
                "Invalid source run identifier"
            )

        provisional = self.is_provisional(
            manifest
        )

        if (
            provisional
            and not self.allow_provisional
        ):

            raise ExceptionSourceUnavailable(
                "Provisional source not authorized"
            )

        return provisional

    def read(
        self,
        source,
        root,
        manifest,
        name,
        required_columns=(),
        maximum_rows=500000,
    ):

        source = Source(source)

        provisional = self.validate_manifest(
            manifest
        )

        if maximum_rows < 1:

            raise ValueError(
                "Invalid source row limit"
            )

        metadata = manifest.get(
            "artifacts", {}
        ).get(name)

        if metadata is None:

            raise ExceptionSourceUnavailable(
                f"Source artifact unavailable: {name}"
            )

        try:

            path = safe_path(
                Path(root),
                metadata["path"],
            )

            verify_fingerprint(
                path,
                metadata,
            )

            parquet = pq.ParquetFile(path)

            rows = parquet.metadata.num_rows

            if rows > maximum_rows:

                raise ExceptionSourceIntegrityError(
                    f"Source row limit exceeded: {name}"
                )

            if (

                metadata.get("rows") is not None

                and metadata["rows"] != rows
            ):

                raise ExceptionSourceIntegrityError(
                    f"Source row count mismatch: {name}"
                )

            missing = set(
                required_columns
            ) - set(
                parquet.schema_arrow.names
            )

            if missing:

                raise ExceptionSourceIntegrityError(
                    f"Missing source columns: {sorted(missing)}"
                )

            frame = parquet.read().to_pandas()

            verify_fingerprint(
                path,
                metadata,
            )

        except ExceptionSourceIntegrityError:
            raise

        except (
            ValueError,
            RuntimeError,
            OSError,
            KeyError,
        ) as error:

            raise ExceptionSourceIntegrityError(
                f"Source integrity validation failed: {name}"
            ) from error

        artifact = VerifiedArtifact(

            source=source,

            run_id=manifest["run_id"],

            name=name,

            path=path,

            sha256=metadata["sha256"],

            rows=rows,

            provisional=provisional,
        )

        key = (
            source.value,
            manifest["run_id"],
            name,
        )

        previous = self._artifacts.get(key)

        if previous is not None:

            if previous[0] != artifact:

                raise ExceptionSourceIntegrityError(
                    "Source artifact changed during collection"
                )

        self._artifacts[key] = (
            artifact,
            dict(metadata),
        )

        return frame, artifact

    def evidence(
        self,
        artifact,
        record_reference,
        business_evidence_verified=False,
    ):

        key = (
            artifact.source.value,
            artifact.run_id,
            artifact.name,
        )

        registered = self._artifacts.get(key)

        if (
            registered is None
            or registered[0] != artifact
        ):

            raise ExceptionSourceIntegrityError(
                "Unregistered exception evidence"
            )

        if artifact.provisional:

            status = EvidenceStatus.PROVISIONAL

        elif business_evidence_verified:

            status = EvidenceStatus.VERIFIED

        else:

            status = EvidenceStatus.UNVERIFIED

        return EvidenceReference(

            source=artifact.source,

            run_id=artifact.run_id,

            artifact=artifact.name,

            artifact_sha256=artifact.sha256,

            record_reference=record_reference,

            status=status,

            provisional=artifact.provisional,
        )

    def revalidate(self):

        for artifact, metadata in (
            self._artifacts.values()
        ):

            try:

                verify_fingerprint(
                    artifact.path,
                    metadata,
                )

            except (
                ValueError,
                RuntimeError,
                OSError,
            ) as error:

                raise ExceptionSourceIntegrityError(
                    f"Source changed during collection: "
                    f"{artifact.name}"
                ) from error

        return True

    def inventory(self):

        return [

            {
                "source": artifact.source.value,

                "run_id": artifact.run_id,

                "artifact": artifact.name,

                "sha256": artifact.sha256,

                "rows": artifact.rows,

                "provisional": artifact.provisional,

                "integrity_verified_at_read": True,
            }

            for artifact, _ in (
                self._artifacts[key]

                for key in sorted(
                    self._artifacts
                )
            )
        ]
