"""CSV ingestion and validation module (Person 1).

MVP / DEMO NOTE:
This is a baseline implementation matching Person 1's fixed public interface
so the full AML Sentinel backend can run end-to-end immediately.
Replace this package with Person 1's final module whenever it is ready.
"""

from __future__ import annotations

import os
from typing import Any

import pandas as pd

REQUIRED_COLUMNS: tuple[str, ...] = (
    "transaction_id",
    "sender_id",
    "receiver_id",
    "amount",
    "timestamp",
    "transaction_type",
    "currency",
    "status",
)

TEXT_COLUMNS: tuple[str, ...] = (
    "transaction_id",
    "sender_id",
    "receiver_id",
    "transaction_type",
    "currency",
    "status",
)


def load_and_validate_csv(file_path: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load a synthetic transaction CSV and validate its schema and rows.

    Args:
        file_path: Path to the uploaded CSV file.

    Returns:
        A tuple ``(clean_df, validation_report)`` where ``clean_df`` is a
        cleaned pandas DataFrame using the 8 fixed shared columns and
        ``validation_report`` is a JSON-serializable summary dictionary.

    Raises:
        FileNotFoundError: If ``file_path`` does not exist.
        ValueError: If any required column is missing or the CSV cannot be parsed.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"CSV file not found: {file_path}")

    try:
        df = pd.read_csv(file_path)
    except Exception as exc:
        raise ValueError(f"Failed to read CSV file: {exc}") from exc

    # Normalize column headers by trimming accidental whitespace only (never rename).
    df.columns = [str(col).strip() for col in df.columns]

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(
            f"Missing required CSV columns: {', '.join(missing_columns)}. "
            f"Expected columns: {', '.join(REQUIRED_COLUMNS)}."
        )

    total_rows = int(len(df))
    issues: list[str] = []

    if total_rows == 0:
        report: dict[str, Any] = {
            "file_name": os.path.basename(file_path),
            "total_rows": 0,
            "valid_rows": 0,
            "invalid_rows": 0,
            "duplicate_rows_removed": 0,
            "required_columns": list(REQUIRED_COLUMNS),
            "missing_columns": [],
            "issues": ["CSV contains headers only (0 transaction rows)."],
        }
        return df.loc[:, list(REQUIRED_COLUMNS)].copy(), report

    working = df.loc[:, list(REQUIRED_COLUMNS)].copy()

    # Drop completely empty rows.
    working = working.dropna(how="all")

    # Trim whitespace on text columns and turn blank strings into NA.
    for col in TEXT_COLUMNS:
        working[col] = working[col].astype("string").str.strip()
        working[col] = working[col].replace("", pd.NA)

    # Parse numeric amount and UTC timestamp safely.
    working["amount"] = pd.to_numeric(working["amount"], errors="coerce")
    working["timestamp"] = pd.to_datetime(
        working["timestamp"], errors="coerce", utc=True
    )

    missing_required_mask = working[list(TEXT_COLUMNS)].isna().any(axis=1)
    bad_amount_mask = working["amount"].isna() | (working["amount"] <= 0)
    bad_timestamp_mask = working["timestamp"].isna()

    if missing_required_mask.any():
        issues.append(
            f"{int(missing_required_mask.sum())} row(s) missing required text values."
        )
    if bad_amount_mask.any():
        issues.append(
            f"{int(bad_amount_mask.sum())} row(s) had invalid or non-positive amounts."
        )
    if bad_timestamp_mask.any():
        issues.append(
            f"{int(bad_timestamp_mask.sum())} row(s) had invalid timestamps."
        )

    invalid_mask = missing_required_mask | bad_amount_mask | bad_timestamp_mask
    clean_df = working.loc[~invalid_mask].copy()

    # Remove duplicate transaction_id rows (keep first occurrence).
    before_dedup = len(clean_df)
    clean_df = clean_df.drop_duplicates(subset=["transaction_id"], keep="first")
    duplicate_rows_removed = int(before_dedup - len(clean_df))
    if duplicate_rows_removed > 0:
        issues.append(
            f"{duplicate_rows_removed} duplicate transaction_id row(s) removed."
        )

    # Convert timestamp back to ISO-8601 strings and amount to float for consistency.
    clean_df["amount"] = clean_df["amount"].astype(float)
    clean_df["timestamp"] = clean_df["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    clean_df = clean_df.reset_index(drop=True)

    valid_rows = int(len(clean_df))
    invalid_rows = int(total_rows - valid_rows - duplicate_rows_removed)

    validation_report: dict[str, Any] = {
        "file_name": os.path.basename(file_path),
        "total_rows": total_rows,
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "duplicate_rows_removed": duplicate_rows_removed,
        "required_columns": list(REQUIRED_COLUMNS),
        "missing_columns": [],
        "issues": issues,
    }
    return clean_df, validation_report
