"""Unit tests for baseline MVP modules (Persons 1, 2, and 3)."""

from pathlib import Path

import pandas as pd
import pytest

from backend.detection import run_rule_checks
from backend.graph_analysis import run_graph_checks
from backend.ingestion import REQUIRED_COLUMNS, load_and_validate_csv


def test_load_and_validate_csv_cleans_bad_and_duplicate_rows(tmp_path: Path) -> None:
    csv_file = tmp_path / "sample.csv"
    csv_file.write_text(
        "\n".join(
            [
                ",".join(REQUIRED_COLUMNS),
                "TX-1,A1,A2,500,2026-12-01T10:00:00Z,TRANSFER,USD,COMPLETED",
                "TX-1,A1,A2,500,2026-12-01T10:00:00Z,TRANSFER,USD,COMPLETED",  # duplicate
                "TX-2,A1,A2,-10,2026-12-01T11:00:00Z,TRANSFER,USD,COMPLETED",  # negative
                "TX-3,A1,,100,2026-12-01T12:00:00Z,TRANSFER,USD,COMPLETED",     # missing receiver
                "TX-4,A2,A3,250,not-a-date,TRANSFER,USD,COMPLETED",             # bad date
            ]
        ),
        encoding="utf-8",
    )

    clean_df, report = load_and_validate_csv(str(csv_file))
    assert list(clean_df.columns) == list(REQUIRED_COLUMNS)
    assert len(clean_df) == 1
    assert report["total_rows"] == 5
    assert report["valid_rows"] == 1
    assert report["duplicate_rows_removed"] == 1
    assert report["invalid_rows"] == 3


def test_load_and_validate_csv_rejects_missing_columns(tmp_path: Path) -> None:
    csv_file = tmp_path / "bad_header.csv"
    csv_file.write_text("transaction_id,amount\nTX-1,100\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Missing required CSV columns"):
        load_and_validate_csv(str(csv_file))


def test_run_rule_checks_detects_demo_patterns() -> None:
    df = pd.DataFrame(
        [
            {
                "transaction_id": "TX-1",
                "sender_id": "A1",
                "receiver_id": "A2",
                "amount": 9500.0,
                "timestamp": "2026-12-01T10:00:00Z",
                "transaction_type": "TRANSFER",
                "currency": "USD",
                "status": "COMPLETED",
            },
            {
                "transaction_id": "TX-2",
                "sender_id": "A1",
                "receiver_id": "A2",
                "amount": 55000.0,
                "timestamp": "2026-12-01T10:30:00Z",
                "transaction_type": "WIRE",
                "currency": "USD",
                "status": "COMPLETED",
            },
            {
                "transaction_id": "TX-3",
                "sender_id": "A3",
                "receiver_id": "A3",
                "amount": 100.0,
                "timestamp": "2026-12-01T11:00:00Z",
                "transaction_type": "TRANSFER",
                "currency": "USD",
                "status": "COMPLETED",
            },
        ]
    )

    alerts = run_rule_checks(df)
    rule_names = {a["rule_name"] for a in alerts}
    assert "near_threshold_transfer" in rule_names
    assert "large_transaction" in rule_names
    assert "rapid_repeat_pair" in rule_names
    assert "self_transfer" in rule_names
    assert all(a["source"] == "rule" for a in alerts)


def test_run_graph_checks_detects_cycle_fan_out_and_fan_in() -> None:
    df = pd.DataFrame(
        [
            # Cycle: A1 -> A2 -> A3 -> A1
            {"transaction_id": "T1", "sender_id": "A1", "receiver_id": "A2", "amount": 1000, "timestamp": "2026-12-01T10:00:00Z", "transaction_type": "WIRE", "currency": "USD", "status": "COMPLETED"},
            {"transaction_id": "T2", "sender_id": "A2", "receiver_id": "A3", "amount": 1000, "timestamp": "2026-12-01T11:00:00Z", "transaction_type": "WIRE", "currency": "USD", "status": "COMPLETED"},
            {"transaction_id": "T3", "sender_id": "A3", "receiver_id": "A1", "amount": 1000, "timestamp": "2026-12-01T12:00:00Z", "transaction_type": "WIRE", "currency": "USD", "status": "COMPLETED"},
            # Fan-out from HUB -> R1, R2, R3
            {"transaction_id": "T4", "sender_id": "HUB", "receiver_id": "R1", "amount": 200, "timestamp": "2026-12-01T13:00:00Z", "transaction_type": "TRANSFER", "currency": "USD", "status": "COMPLETED"},
            {"transaction_id": "T5", "sender_id": "HUB", "receiver_id": "R2", "amount": 200, "timestamp": "2026-12-01T13:05:00Z", "transaction_type": "TRANSFER", "currency": "USD", "status": "COMPLETED"},
            {"transaction_id": "T6", "sender_id": "HUB", "receiver_id": "R3", "amount": 200, "timestamp": "2026-12-01T13:10:00Z", "transaction_type": "TRANSFER", "currency": "USD", "status": "COMPLETED"},
            # Fan-in to SINK <- R1, R2, R3
            {"transaction_id": "T7", "sender_id": "R1", "receiver_id": "SINK", "amount": 200, "timestamp": "2026-12-01T14:00:00Z", "transaction_type": "TRANSFER", "currency": "USD", "status": "COMPLETED"},
            {"transaction_id": "T8", "sender_id": "R2", "receiver_id": "SINK", "amount": 200, "timestamp": "2026-12-01T14:05:00Z", "transaction_type": "TRANSFER", "currency": "USD", "status": "COMPLETED"},
            {"transaction_id": "T9", "sender_id": "R3", "receiver_id": "SINK", "amount": 200, "timestamp": "2026-12-01T14:10:00Z", "transaction_type": "TRANSFER", "currency": "USD", "status": "COMPLETED"},
        ]
    )

    alerts = run_graph_checks(df)
    rule_names = {a["rule_name"] for a in alerts}
    assert "circular_flow_cycle" in rule_names
    assert "high_fan_out" in rule_names
    assert "high_fan_in" in rule_names
    assert all(a["source"] == "graph" for a in alerts)


def test_empty_dataframes_return_empty_lists() -> None:
    empty_df = pd.DataFrame(columns=list(REQUIRED_COLUMNS))
    assert run_rule_checks(empty_df) == []
    assert run_graph_checks(empty_df) == []
