
import csv
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass
class ReadResult:
    dataframe: pd.DataFrame
    encoding: str
    filename: str
    delimiter: str


class CSVReader:

    def __init__(
        self,
        encodings: list[str] | None = None,
        delimiter: str = ",",
    ):
        self.encodings = encodings or [
            "utf-8-sig",
            "cp1252",
        ]

        self.delimiter = delimiter

    def read(self, path: Path) -> ReadResult:

        path = Path(path)

        if not path.is_file():
            raise FileNotFoundError(path)

        last_error = None

        for encoding in self.encodings:

            try:
                with path.open(
                    encoding=encoding,
                    newline="",
                ) as file:

                    reader = csv.reader(
                        file,
                        delimiter=self.delimiter,
                        strict=True,
                    )

                    header = next(reader, None)

                    if not header:
                        raise ValueError(
                            "CSV has no header"
                        )

                    if len(header) != len(set(header)):
                        raise ValueError(
                            "Duplicate column names detected"
                        )

                    if any(
                        not column.strip()
                        for column in header
                    ):
                        raise ValueError(
                            "Blank column name detected"
                        )

                    for row in reader:

                        if not row:
                            continue

                        if len(row) != len(header):
                            raise ValueError(
                                f"Inconsistent field count "
                                f"near line {reader.line_num}"
                            )

                df = pd.read_csv(
                    path,
                    encoding=encoding,
                    sep=self.delimiter,
                    dtype="string",
                    keep_default_na=False,
                    na_filter=False,
                    on_bad_lines="error",
                    low_memory=False,
                    index_col=False,
                )

                return ReadResult(
                    dataframe=df,
                    encoding=encoding,
                    filename=path.name,
                    delimiter=self.delimiter,
                )

            except UnicodeDecodeError as error:
                last_error = error

        raise ValueError(
            f"Unable to decode {path.name}"
        ) from last_error
