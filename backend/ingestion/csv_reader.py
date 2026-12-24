"""CSV reader and public entry point for transaction ingestion."""

from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Any

import pandas as pd

from backend.ingestion.cleaner import build_clean_dataframe, trim_text
from backend.ingestion.schema import (
    REQUIRED_COLUMNS,
    build_validation_report,
    empty_clean_dataframe,
)
from backend.ingestion.validator import validate_rows


def _failure_result(error_message: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return an empty DataFrame and a report describing a file-level error."""
    return (
        empty_clean_dataframe(),
        build_validation_report(errors=[error_message]),
    )


def _find_duplicate_columns(headers: list[str]) -> list[str]:
    """Return duplicate column names while preserving order of first duplicate."""
    seen: set[str] = set()
    duplicates: list[str] = []
    for header in headers:
        if header in seen and header not in duplicates:
            duplicates.append(header)
        seen.add(header)
    return duplicates


def _read_csv_as_text_rows(
    path: Path,
) -> tuple[list[str], list[dict[str, str]], str | None]:
    """Read header and rows strictly as text without altering numeric-looking IDs."""
    try:
        # Read with csv.reader first so duplicate headers and raw text are preserved.
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            all_rows = list(reader)
    except UnicodeDecodeError:
        return [], [], "Unable to read CSV file: invalid text encoding."
    except PermissionError:
        return [], [], "Unable to read CSV file: permission denied."
    except csv.Error:
        return [], [], "Unable to parse CSV file: malformed format."
    except OSError:
        return [], [], "Unable to read CSV file."

    if not all_rows or all(not trim_text(cell) for row in all_rows for cell in row):
        return [], [], "CSV file is empty."

    headers = [trim_text(col) for col in all_rows[0]]

    # Check duplicate columns before building row dictionaries.
    duplicates = _find_duplicate_columns(headers)
    if duplicates:
        return [], [], f"Duplicate column(s) found: {', '.join(duplicates)}."

    # Check all required columns exist (extra columns are allowed and ignored).
    missing = [col for col in REQUIRED_COLUMNS if col not in headers]
    if missing:
        return [], [], f"Missing required column(s): {', '.join(missing)}."

    data_rows = all_rows[1:]
    if not data_rows:
        return headers, [], "CSV file contains no data rows."

    col_indices = {col: headers.index(col) for col in REQUIRED_COLUMNS}
    raw_rows: list[dict[str, str]] = []
    for row in data_rows:
        record: dict[str, str] = {}
        for col, idx in col_indices.items():
            # Short rows are padded with "" so the validator rejects them explicitly.
            record[col] = row[idx] if idx < len(row) else ""
        raw_rows.append(record)

    return headers, raw_rows, None


def load_and_validate_csv(
    file_path: str | os.PathLike[str],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load a transaction CSV file, validate every row, and return clean data + report.

    File-level errors do not raise exceptions; they return an empty DataFrame
    with the 8 required columns and a clear message in ``report["errors"]``.
    """
    try:
        path = Path(file_path)
    except (TypeError, ValueError):
        return _failure_result("Invalid file path.")

    try:
        if not path.exists():
            return _failure_result("CSV file not found.")
        if not path.is_file():
            return _failure_result("Provided path is not a file.")
    except OSError:
        return _failure_result("Unable to access CSV file.")

    _, raw_rows, read_error = _read_csv_as_text_rows(path)
    if read_error is not None:
        return _failure_result(read_error)

    valid_records, rejected_records = validate_rows(raw_rows)
    clean_df = build_clean_dataframe(valid_records)
    report = build_validation_report(
        total_rows=len(raw_rows),
        valid_rows=len(valid_records),
        rejected_records=rejected_records,
        errors=[],
    )
    return clean_df, report
