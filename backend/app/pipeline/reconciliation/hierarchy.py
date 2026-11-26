
from dataclasses import dataclass
import json

import numpy as np
import pandas as pd

from scipy.sparse import csr_matrix


@dataclass
class ForecastHierarchy:

    bottom: pd.DataFrame
    nodes: pd.DataFrame
    matrix: csr_matrix


def node_id(level, *values):

    return json.dumps(
        [level, *map(str, values)],
        ensure_ascii=False,
        separators=(",", ":"),
    )


def build_hierarchy(bottom):

    columns = [
        "SKU_ID",
        "Region",
        "Product_Family",
    ]

    frame = bottom[columns].copy()

    for column in columns:

        frame[column] = (
            frame[column]
            .astype("string")
            .str.strip()
        )

    if frame.isna().any().any():

        raise ValueError(
            "Missing hierarchy identifiers"
        )

    if frame.eq("").any().any():

        raise ValueError(
            "Blank hierarchy identifiers"
        )

    frame = (
        frame.drop_duplicates()
        .sort_values(
            ["SKU_ID", "Region"]
        )
        .reset_index(drop=True)
    )

    if frame.empty:

        raise ValueError(
            "Empty forecast hierarchy"
        )

    if frame.duplicated(
        ["SKU_ID", "Region"]
    ).any():

        raise ValueError(
            "Conflicting hierarchy membership"
        )

    if frame.groupby(
        "SKU_ID"
    )["Product_Family"].nunique().gt(1).any():

        raise ValueError(
            "SKU belongs to multiple families"
        )

    records = []
    indices = {}

    rows = []
    cols = []

    def add(level, values, position):

        identifier = node_id(
            level, *values
        )

        if identifier not in indices:

            indices[identifier] = len(records)

            records.append({
                "Node_ID": identifier,
                "Level": level,
            })

        rows.append(
            indices[identifier]
        )

        cols.append(position)

    for position, row in enumerate(
        frame.itertuples(index=False)
    ):

        add(
            "portfolio",
            [],
            position,
        )

        add(
            "family",
            [row.Product_Family],
            position,
        )

        add(
            "region",
            [row.Region],
            position,
        )

        add(
            "family_region",
            [
                row.Product_Family,
                row.Region,
            ],
            position,
        )

        add(
            "sku",
            [row.SKU_ID],
            position,
        )

        add(
            "sku_region",
            [
                row.SKU_ID,
                row.Region,
            ],
            position,
        )

    matrix = csr_matrix(
        (
            np.ones(
                len(rows),
                dtype=float,
            ),

            (rows, cols),
        ),

        shape=(
            len(records),
            len(frame),
        ),
    )

    return ForecastHierarchy(
        bottom=frame,

        nodes=pd.DataFrame(records),

        matrix=matrix,
    )
