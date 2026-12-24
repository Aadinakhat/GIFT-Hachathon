"""Row-level validation for raw transaction CSV records."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from backend.ingestion.cleaner import normalize_row, normalize_timestamp_text
from backend.ingestion.schema import (
    ALLOWED_STATUSES,
    CURRENCY_PATTERN,
    REQUIRED_COLUMNS,
    TIMESTAMP_PATTERN,
)


def _validate_amount(raw_amount: str) -> tuple[float | None, str | None]:
    """Validate amount is a finite float strictly greater than 0."""
    try:
        value = float(raw_amount)
    except ValueError:
        return None, "amount must be a valid number"

    if not math.isfinite(value):
        return None, "amount must be a finite number"
    if value <= 0:
        return None, "amount must be greater than 0"
    return value, None


def _validate_timestamp(raw_timestamp: str) -> tuple[str | None, str | None]:
    """Validate timestamp matches YYYY-MM-DD HH:MM:SS (or 'T' separator), no timezone."""
    if not TIMESTAMP_PATTERN.match(raw_timestamp):
        return None, "timestamp must match YYYY-MM-DD HH:MM:SS (no timezone)"

    normalized = normalize_timestamp_text(raw_timestamp)
    try:
        # Parse strictly to reject impossible calendar dates like 2026-02-30.
        datetime.strptime(normalized, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None, "timestamp is not a valid calendar date/time"
    return normalized, None


def validate_rows(
    raw_rows: list[dict[str, str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate raw rows and return (valid_records, rejected_records).

    Uniqueness of transaction_id is tracked only against previously accepted
    valid rows, so the first valid occurrence is kept and later ones rejected.
    """
    valid_records: list[dict[str, Any]] = []
    rejected_records: list[dict[str, Any]] = []
    seen_valid_ids: set[str] = set()

    for row_number, raw_row in enumerate(raw_rows, start=1):
        row = normalize_row(raw_row)
        reasons: list[str] = []

        # 1. Check required fields are not blank.
        blank_fields = [col for col in REQUIRED_COLUMNS if not row[col]]
        if blank_fields:
            reasons.append(f"blank required field(s): {', '.join(blank_fields)}")

        # 2. Validate amount when present.
        parsed_amount: float | None = None
        if row["amount"]:
            parsed_amount, amount_error = _validate_amount(row["amount"])
            if amount_error:
                reasons.append(amount_error)

        # 3. Validate timestamp when present.
        parsed_timestamp: str | None = None
        if row["timestamp"]:
            parsed_timestamp, ts_error = _validate_timestamp(row["timestamp"])
            if ts_error:
                reasons.append(ts_error)

        # 4. Validate currency when present.
        if row["currency"] and not CURRENCY_PATTERN.match(row["currency"]):
            reasons.append("currency must be a 3-letter code")

        # 5. Validate status when present.
        if row["status"] and row["status"] not in ALLOWED_STATUSES:
            reasons.append(
                f"unsupported status '{row['status']}' (allowed: SUCCESS, FAILED, PENDING)"
            )

        # 6. Check transaction_id uniqueness against previously accepted valid rows.
        txn_id = row["transaction_id"]
        if txn_id and txn_id in seen_valid_ids:
            reasons.append("duplicate transaction_id")

        if reasons:
            rejected_records.append(
                {
                    "row_number": row_number,
                    "transaction_id": txn_id if txn_id else None,
                    "reason": "; ".join(reasons),
                }
            )
            continue

        # Record is valid across every check; mark its ID as seen and keep it.
        seen_valid_ids.add(txn_id)
        valid_records.append(
            {
                "transaction_id": txn_id,
                "sender_id": row["sender_id"],
                "receiver_id": row["receiver_id"],
                "amount": parsed_amount,
                "timestamp": parsed_timestamp,
                "transaction_type": row["transaction_type"],
                "currency": row["currency"],
                "status": row["status"],
            }
        )

    return valid_records, rejected_records
