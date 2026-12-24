"""Schema constants and helper builders for transaction ingestion."""

from __future__ import annotations

import re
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

ID_COLUMNS: tuple[str, ...] = (
    "transaction_id",
    "sender_id",
    "receiver_id",
)

UPPERCASE_COLUMNS: tuple[str, ...] = (
    "transaction_type",
    "currency",
    "status",
)

ALLOWED_STATUSES: frozenset[str] = frozenset({"SUCCESS", "FAILED", "PENDING"})

# Accepts YYYY-MM-DD HH:MM:SS or YYYY-MM-DDTHH:MM:SS with no timezone suffix.
TIMESTAMP_PATTERN: re.Pattern[str] = re.compile(
    r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}$"
)

CURRENCY_PATTERN: re.Pattern[str] = re.compile(r"^[A-Za-z]{3}$")


def empty_clean_dataframe() -> pd.DataFrame:
    """Return an empty DataFrame with the exact 8 columns and expected dtypes."""
    data: dict[str, pd.Series] = {
        "transaction_id": pd.Series(dtype="string"),
        "sender_id": pd.Series(dtype="string"),
        "receiver_id": pd.Series(dtype="string"),
        "amount": pd.Series(dtype="float64"),
        "timestamp": pd.Series(dtype="datetime64[ns]"),
        "transaction_type": pd.Series(dtype="string"),
        "currency": pd.Series(dtype="string"),
        "status": pd.Series(dtype="string"),
    }
    return pd.DataFrame(data, columns=list(REQUIRED_COLUMNS))


def build_validation_report(
    total_rows: int = 0,
    valid_rows: int = 0,
    rejected_records: list[dict[str, Any]] | None = None,
    errors: list[str] | None = None,
) -> dict[str, Any]:
    """Build a plain JSON-serializable validation report dictionary."""
    records = list(rejected_records) if rejected_records is not None else []
    error_list = list(errors) if errors is not None else []
    return {
        "total_rows": int(total_rows),
        "valid_rows": int(valid_rows),
        "rejected_rows": int(len(records)),
        "rejected_records": records,
        "errors": error_list,
    }
