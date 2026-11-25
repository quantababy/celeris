
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from app.core.config import settings


@dataclass(frozen=True)
class DatasetDefinition:
    name: str
    filename: str
    required: bool = False
    required_columns: tuple[str, ...] = field(
        default_factory=tuple
    )
    primary_key: tuple[str, ...] = field(
        default_factory=tuple
    )


class DatasetRegistry:

    def __init__(
        self,
        config_path: Path | None = None,
        raw_dir: Path | None = None,
    ):
        self.config_path = (
            config_path
            or settings.BASE_DIR / "config" / "datasets.yaml"
        )

        self.raw_dir = raw_dir or settings.RAW_DIR

        with self.config_path.open(
            encoding="utf-8"
        ) as file:
            self.config = yaml.safe_load(file)

        self.datasets = {
            name: DatasetDefinition(
                name=name,
                filename=value["filename"],
                required=value.get("required", False),
                required_columns=tuple(
                    value.get("required_columns", [])
                ),
                primary_key=tuple(
                    value.get("primary_key", [])
                ),
            )
            for name, value
            in self.config.get("datasets", {}).items()
        }

    @property
    def expected_count(self) -> int:
        return self.config.get(
            "expected_file_count", 7
        )

    @property
    def strict(self) -> bool:
        return self.config.get(
            "strict_registry", False
        )

    def discover(self) -> list[Path]:

        if not self.raw_dir.exists():
            return []

        return sorted(
            path
            for path in self.raw_dir.iterdir()
            if path.is_file()
            and path.suffix.lower() == ".csv"
        )

    def identify(
        self,
        path: Path,
    ) -> DatasetDefinition:

        for definition in self.datasets.values():
            if (
                definition.filename.casefold()
                == path.name.casefold()
            ):
                return definition

        return DatasetDefinition(
            name=path.stem,
            filename=path.name,
        )

    def missing_required(self) -> list[str]:

        found = {
            path.name.casefold()
            for path in self.discover()
        }

        return sorted(
            definition.filename
            for definition in self.datasets.values()
            if definition.required
            and definition.filename.casefold()
            not in found
        )
