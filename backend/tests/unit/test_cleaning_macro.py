
import pandas as pd

from app.pipeline.cleaning.ledger import IssueLedger

from app.pipeline.cleaning.macro import (
    MacroCleaner,
)


def clean(df, cleaner=None):

    cleaner = cleaner or MacroCleaner()

    return cleaner.clean(
        df,
        IssueLedger(),
        "macro_fixture.csv",
        date_column="Date",
        indicator_columns=["PMI"],
        history_start="2026-01-01",
        history_end="2026-03-01",
        forecast_end="2026-05-01",
    )


def test_continuous_calendar():

    df = pd.DataFrame({
        "Date": ["2026-01", "2026-03"],
        "PMI": ["50", "52"],
    })

    result = clean(df)

    assert len(result) == 5


def test_causal_fill():

    df = pd.DataFrame({
        "Date": ["2026-01", "2026-03"],
        "PMI": ["50", "52"],
    })

    result = clean(df)

    assert result.iloc[1]["PMI"] == 50

    assert result.iloc[1]["_PMI_status"] == (
        "imputed_causal"
    )


def test_future_projection_not_imputed():

    df = pd.DataFrame({
        "Date": ["2026-03"],
        "PMI": ["52"],
    })

    result = clean(df)

    assert pd.isna(result.iloc[3]["PMI"])

    assert result.iloc[3]["data_period"] == (
        "projection"
    )


def test_duplicate_months_resolved():

    df = pd.DataFrame({
        "Date": ["2026-01", "Jan-26"],
        "PMI": ["50", "50"],
    })

    result = clean(df)

    assert result.iloc[0]["PMI"] == 50


def test_conflicting_months_preserved_as_unknown():

    df = pd.DataFrame({
        "Date": [
            "2026-01",
            "2026-02",
            "2026-02",
        ],
        "PMI": ["50", "51", "70"],
    })

    result = clean(df)

    assert pd.isna(result.iloc[1]["PMI"])


def test_configured_bounds():

    df = pd.DataFrame({
        "Date": ["2026-01"],
        "PMI": ["150"],
    })

    result = clean(
        df,
        MacroCleaner(
            bounds={"PMI": (0, 100)}
        ),
    )

    assert pd.isna(result.iloc[0]["PMI"])


def test_reviewed_scale_correction():

    df = pd.DataFrame({
        "Date": ["2026-01"],
        "PMI": ["5000"],
    })

    result = clean(
        df,
        MacroCleaner(
            scale_factors={"PMI": 0.01}
        ),
    )

    assert result.iloc[0]["PMI"] == 50
