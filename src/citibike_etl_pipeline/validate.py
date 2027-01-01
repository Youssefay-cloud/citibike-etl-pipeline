"""Lightweight ODCS v3 data contract validator for transformed Citi Bike data.

Reads the rules from contracts/citibike_accepted.odcs.yaml and checks a Polars
DataFrame against them before data is written to Parquet or loaded to BigQuery.
"""

from pathlib import Path
from typing import Any

import polars as pl
import yaml

# Resolve the default contract path relative to the repository root
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONTRACT_PATH = PROJECT_ROOT / "contracts" / "citibike_accepted.odcs.yaml"


def load_contract(contract_path: Path = DEFAULT_CONTRACT_PATH) -> dict[str, Any]:
    """Read the ODCS v3 YAML file and return it as a Python dictionary."""
    with contract_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def _check_type(dtype: pl.DataType, expected_type: str) -> bool:
    """Return True if a Polars column dtype matches an ODCS logicalType."""
    if expected_type == "string":
        return dtype == pl.String
    if expected_type == "number":
        return dtype.is_numeric()
    if expected_type == "boolean":
        return dtype == pl.Boolean
    if expected_type == "date":
        return dtype == pl.Date
    if expected_type == "timestamp":
        return isinstance(dtype, pl.Datetime)
    return False


def _check_column(df: pl.DataFrame, prop: dict[str, Any]) -> list[str]:
    """Validate a single column against its ODCS property definition.

    Checks existence, data type, non-null (required), uniqueness, allowed enum
    values, and exclusiveMinimum bounds. Returns any violations found.
    """
    errors: list[str] = []
    name = prop["name"]

    # 1. Column must exist
    if name not in df.columns:
        return [f"Missing column: '{name}'"]

    col = df[name]

    # 2. Polars dtype must match ODCS logicalType
    expected_type = prop["logicalType"]
    if not _check_type(col.dtype, expected_type):
        errors.append(f"'{name}': expected {expected_type}, got {col.dtype}")

    # 3. Required columns cannot contain nulls
    if prop.get("required") and col.null_count() > 0:
        errors.append(f"'{name}': has {col.null_count()} null(s) but is required")

    # 4. Unique columns (like ride_id) cannot contain duplicates
    if prop.get("unique") and col.n_unique() != df.height:
        dups = df.height - col.n_unique()
        errors.append(f"'{name}': has {dups} duplicate(s) but must be unique")

    # 5. Optional constraints under logicalTypeOptions (enum & exclusiveMinimum)
    options = prop.get("logicalTypeOptions", {})

    if "enum" in options:
        unexpected = set(col.drop_nulls().unique().to_list()) - set(options["enum"])
        if unexpected:
            errors.append(f"'{name}': unexpected values {sorted(unexpected)}")

    if "exclusiveMinimum" in options:
        min_val = options["exclusiveMinimum"]
        bad_rows = int((col <= min_val).sum())
        if bad_rows > 0:
            errors.append(f"'{name}': {bad_rows} row(s) <= {min_val}")

    return errors


def validate_accepted_df(
    df: pl.DataFrame,
    contract_path: Path = DEFAULT_CONTRACT_PATH,
) -> list[str]:
    """Validate an entire DataFrame against the ODCS v3 contract.

    Returns an empty list [] when the DataFrame passes every rule, or a list
    of human-readable error strings describing every contract violation.
    """
    contract = load_contract(contract_path)
    schema_def = contract["schema"][0]
    violations: list[str] = []

    # Check table-level rule: rowCount must be > 0
    for rule in schema_def.get("quality", []):
        if rule.get("metric") == "rowCount" and df.height <= rule["mustBeGreaterThan"]:
            violations.append(f"rowCount is {df.height}, expected > {rule['mustBeGreaterThan']}")

    # Check every column defined in the ODCS properties list
    for prop in schema_def["properties"]:
        violations.extend(_check_column(df, prop))

    return violations
