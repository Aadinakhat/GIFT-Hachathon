"""Unit tests for the AML Sentinel CSV ingestion and validation module."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from backend.ingestion.csv_reader import load_and_validate_csv
from backend.ingestion.schema import REQUIRED_COLUMNS

HEADER = ",".join(REQUIRED_COLUMNS)
SAMPLE_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"


def _write_csv(path: Path, lines: list[str]) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _assert_report_contract(df: pd.DataFrame, report: dict) -> None:
    assert list(df.columns) == list(REQUIRED_COLUMNS)
    assert list(df.index) == list(range(len(df)))
    assert report["total_rows"] == report["valid_rows"] + report["rejected_rows"]
    assert report["valid_rows"] == len(df)
    assert report["rejected_rows"] == len(report["rejected_records"])
    # Ensure entire report is plain JSON-serializable Python types.
    serialized = json.dumps(report)
    assert isinstance(serialized, str)


def test_valid_file_and_normalization(tmp_path: Path) -> None:
    csv_file = _write_csv(
        tmp_path / "valid.csv",
        [
            f" {HEADER} , extra_col ",
            " 00123 , accA , accB , 1500.50 , 2026-10-05T09:30:00 , wire , usd , success , ignored ",
            "00124,accC,accC,200,2026-10-05 10:00:00,upi,inr,failed,ignored",
            "00125,accD,accE,350,2026-10-05 10:05:00,neft,eur,Pending,ignored",
        ],
    )

    df, report = load_and_validate_csv(csv_file)

    _assert_report_contract(df, report)
    assert report["errors"] == []
    assert report["total_rows"] == 3
    assert report["valid_rows"] == 3
    assert report["rejected_rows"] == 0

    # Leading zeros and ID case must be preserved.
    assert df["transaction_id"].tolist() == ["00123", "00124", "00125"]
    assert df["sender_id"].tolist() == ["accA", "accC", "accD"]
    assert df["receiver_id"].tolist() == ["accB", "accC", "accE"]

    # Types, currencies, and statuses must be uppercased.
    assert df["transaction_type"].tolist() == ["WIRE", "UPI", "NEFT"]
    assert df["currency"].tolist() == ["USD", "INR", "EUR"]
    assert df["status"].tolist() == ["SUCCESS", "FAILED", "PENDING"]

    # Check column dtypes.
    assert pd.api.types.is_string_dtype(df["transaction_id"])
    assert pd.api.types.is_float_dtype(df["amount"])
    assert pd.api.types.is_datetime64_any_dtype(df["timestamp"])


def test_missing_column(tmp_path: Path) -> None:
    cols_without_status = ",".join(c for c in REQUIRED_COLUMNS if c != "status")
    csv_file = _write_csv(
        tmp_path / "missing_col.csv",
        [
            cols_without_status,
            "T1,A1,B1,100,2026-10-01 10:00:00,UPI,INR",
        ],
    )

    df, report = load_and_validate_csv(csv_file)

    _assert_report_contract(df, report)
    assert len(df) == 0
    assert report["errors"]
    assert "status" in report["errors"][0]


def test_duplicate_column(tmp_path: Path) -> None:
    csv_file = _write_csv(
        tmp_path / "dup_col.csv",
        [
            f"{HEADER},amount",
            "T1,A1,B1,100,2026-10-01 10:00:00,UPI,INR,SUCCESS,200",
        ],
    )

    df, report = load_and_validate_csv(csv_file)

    _assert_report_contract(df, report)
    assert len(df) == 0
    assert report["errors"]
    assert "amount" in report["errors"][0]


def test_missing_file_does_not_raise_or_leak_path(tmp_path: Path) -> None:
    missing_path = tmp_path / "does_not_exist.csv"

    df, report = load_and_validate_csv(missing_path)

    _assert_report_contract(df, report)
    assert len(df) == 0
    assert report["errors"]
    assert str(missing_path) not in report["errors"][0]


def test_empty_file(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")

    df, report = load_and_validate_csv(empty_file)

    _assert_report_contract(df, report)
    assert len(df) == 0
    assert report["errors"]


def test_blank_id_is_rejected_with_null_transaction_id(tmp_path: Path) -> None:
    csv_file = _write_csv(
        tmp_path / "blank_id.csv",
        [
            HEADER,
            " ,A1,B1,100,2026-10-01 10:00:00,UPI,INR,SUCCESS",
            "T2, ,B2,200,2026-10-01 10:05:00,UPI,INR,SUCCESS",
        ],
    )

    df, report = load_and_validate_csv(csv_file)

    _assert_report_contract(df, report)
    assert report["total_rows"] == 2
    assert report["valid_rows"] == 0
    assert report["rejected_rows"] == 2
    assert report["rejected_records"][0]["row_number"] == 1
    assert report["rejected_records"][0]["transaction_id"] is None
    assert "transaction_id" in report["rejected_records"][0]["reason"]
    assert report["rejected_records"][1]["row_number"] == 2
    assert report["rejected_records"][1]["transaction_id"] == "T2"
    assert "sender_id" in report["rejected_records"][1]["reason"]


def test_duplicate_id_keeps_first_valid_occurrence(tmp_path: Path) -> None:
    csv_file = _write_csv(
        tmp_path / "dup_id.csv",
        [
            HEADER,
            # Invalid first row with T1 should NOT block a later valid T1.
            "T1,A1,B1,-50,2026-10-01 10:00:00,UPI,INR,SUCCESS",
            # First valid T1: keep this one.
            "T1,A1,B1,150,2026-10-01 10:05:00,UPI,INR,SUCCESS",
            # Duplicate valid T1: reject this one.
            "T1,A2,B2,250,2026-10-01 10:10:00,UPI,INR,SUCCESS",
        ],
    )

    df, report = load_and_validate_csv(csv_file)

    _assert_report_contract(df, report)
    assert report["total_rows"] == 3
    assert report["valid_rows"] == 1
    assert report["rejected_rows"] == 2
    assert df["amount"].tolist() == [150.0]
    assert report["rejected_records"][0]["row_number"] == 1
    assert report["rejected_records"][1]["row_number"] == 3
    assert "duplicate transaction_id" in report["rejected_records"][1]["reason"]


@pytest.mark.parametrize("bad_amount", ["-100", "0", "0.0", "abc", "NaN", "inf", "-inf"])
def test_invalid_amounts_rejected(tmp_path: Path, bad_amount: str) -> None:
    csv_file = _write_csv(
        tmp_path / "bad_amount.csv",
        [
            HEADER,
            f"T1,A1,B1,{bad_amount},2026-10-01 10:00:00,UPI,INR,SUCCESS",
        ],
    )

    df, report = load_and_validate_csv(csv_file)

    _assert_report_contract(df, report)
    assert report["total_rows"] == 1
    assert report["valid_rows"] == 0
    assert report["rejected_rows"] == 1
    assert "amount" in report["rejected_records"][0]["reason"]


@pytest.mark.parametrize(
    "bad_ts",
    [
        "2026/10/01 10:00:00",
        "2026-10-01",
        "2026-10-01T10:00:00Z",
        "2026-10-01 10:00:00+05:30",
        "2026-02-30 10:00:00",
        "not-a-timestamp",
    ],
)
def test_invalid_timestamps_rejected(tmp_path: Path, bad_ts: str) -> None:
    csv_file = _write_csv(
        tmp_path / "bad_ts.csv",
        [
            HEADER,
            f"T1,A1,B1,100, {bad_ts} ,UPI,INR,SUCCESS",
        ],
    )

    df, report = load_and_validate_csv(csv_file)

    _assert_report_contract(df, report)
    assert report["total_rows"] == 1
    assert report["valid_rows"] == 0
    assert report["rejected_rows"] == 1
    assert "timestamp" in report["rejected_records"][0]["reason"]


def test_unsupported_status_and_multiple_reasons(tmp_path: Path) -> None:
    csv_file = _write_csv(
        tmp_path / "bad_status.csv",
        [
            HEADER,
            "T1,A1,B1,100,2026-10-01 10:00:00,UPI,INR,CANCELLED",
            "T2,A1,B1,-5,bad-date,UPI,IN,UNKNOWN",
        ],
    )

    df, report = load_and_validate_csv(csv_file)

    _assert_report_contract(df, report)
    assert report["valid_rows"] == 0
    assert report["rejected_rows"] == 2
    assert "status" in report["rejected_records"][0]["reason"]

    multi_reason = report["rejected_records"][1]["reason"]
    assert "amount" in multi_reason
    assert "timestamp" in multi_reason
    assert "currency" in multi_reason
    assert "status" in multi_reason


def test_sample_transactions_csv_counts_and_patterns() -> None:
    df, report = load_and_validate_csv(SAMPLE_CSV_PATH)

    _assert_report_contract(df, report)
    assert report["errors"] == []
    assert report["total_rows"] == 50
    assert report["valid_rows"] == 46
    assert report["rejected_rows"] == 4

    rejected_ids = [r["transaction_id"] for r in report["rejected_records"]]
    assert rejected_ids == ["TXN_047", "TXN_048", "TXN_031", "TXN_050"]

    # Sanity-check that valid normalized data contains expected planted IDs.
    assert df["transaction_id"].is_unique
    assert (df["amount"] > 0).all()
    assert set(df["status"].unique()).issubset({"SUCCESS", "FAILED", "PENDING"})
