"""Cleaning and type-conversion helpers for transaction records."""

from __future__ import annotations

from typing import Any

import pandas as pd

from backend.ingestion.schema import (
    REQUIRED_COLUMNS,
    UPPERCASE_COLUMNS,
    empty_clean_dataframe,
)


def trim_text(value: str | None) -> str:
    """Convert a value to text safely and trim surrounding whitespace."""
    if value is None:
        return ""
    return str(value).strip()


def normalize_timestamp_text(value: str) -> str:
    """Replace ISO 'T' separator with a space so timestamps parse uniformly."""
    return value.replace("T", " ", 1)


def normalize_row(raw_row: dict[str, str]) -> dict[str, str]:
    """Trim all required fields and uppercase type, currency, and status only."""
    cleaned: dict[str, str] = {}
    for col in REQUIRED_COLUMNS:
        value = trim_text(raw_row.get(col, ""))
        if col in UPPERCASE_COLUMNS:
            value = value.upper()
        cleaned[col] = value
    return cleaned


def build_clean_dataframe(valid_rows: list[dict[str, Any]]) -> pd.DataFrame:
    """Build the standardized DataFrame with fixed column order and dtypes."""
    if not valid_rows:
        return empty_clean_dataframe()

    df = pd.DataFrame(valid_rows, columns=list(REQUIRED_COLUMNS))
    df["transaction_id"] = df["transaction_id"].astype("string")
    df["sender_id"] = df["sender_id"].astype("string")
    df["receiver_id"] = df["receiver_id"].astype("string")
    df["amount"] = df["amount"].astype("float64")
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="%Y-%m-%d %H:%M:%S")
    df["transaction_type"] = df["transaction_type"].astype("string")
    df["currency"] = df["currency"].astype("string")
    df["status"] = df["status"].astype("string")
    return df.reset_index(drop=True)
