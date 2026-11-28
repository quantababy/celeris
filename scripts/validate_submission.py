"""Validate prediction keys and preserve original competition key formatting."""
import argparse
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

KEYS = ["Date", "SKU_ID", "Region"]
TARGET = "Units_Sold_Forecast"


def key(row):
    raw = row["Date"]
    parsed = date.fromisoformat(raw + "-01" if len(raw) == 7 else raw)
    if parsed.day != 1 or not row["SKU_ID"] or not row["Region"]:
        raise ValueError("Invalid business key")
    return parsed, row["SKU_ID"], row["Region"]


def validate(test_path, prediction_path, output_path):
    with open(test_path, encoding="utf-8-sig", newline="") as f:
        expected = list(csv.DictReader(f))
    if not expected or len({key(r) for r in expected}) != len(expected):
        raise ValueError("Empty or duplicate test keys")
    predictions = {}
    with open(prediction_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != KEYS + [TARGET]:
            raise ValueError("Invalid prediction header")
        for row in reader:
            k = key(row)
            try:
                value = Decimal(row[TARGET])
            except (InvalidOperation, TypeError) as e:
                raise ValueError("Invalid prediction") from e
            if k in predictions or not value.is_finite() or value < 0 or value != value.to_integral_value():
                raise ValueError("Duplicate key or invalid prediction")
            predictions[k] = int(value)
    if predictions.keys() != {key(r) for r in expected}:
        raise ValueError("Missing or unexpected prediction keys")
    output = Path(output_path)
    if output.resolve() in {Path(test_path).resolve(), Path(prediction_path).resolve()}:
        raise ValueError("Output must differ from inputs")
    with output.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=KEYS + [TARGET])
        writer.writeheader()
        for row in expected:
            writer.writerow({**{k: row[k] for k in KEYS}, TARGET: predictions[key(row)]})
    print(f"Validated {len(expected):,} predictions; wrote {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("test")
    parser.add_argument("predictions")
    parser.add_argument("output")
    args = parser.parse_args()
    validate(args.test, args.predictions, args.output)
