
import pandas as pd

from backend.detection.rule_engine import run_rule_checks


def sample_transactions():
    return pd.DataFrame([
        {
            "transaction_id": "T001",
            "sender_id": "A",
            "receiver_id": "B",
            "amount": 90000,
            "timestamp": "2026-12-20 10:00:00",
            "status": "SUCCESS"
        },
        {
            "transaction_id": "T002",
            "sender_id": "B",
            "receiver_id": "C",
            "amount": 85000,
            "timestamp": "2026-12-20 10:12:00",
            "status": "SUCCESS"
        },
        {
            "transaction_id": "T003",
            "sender_id": "D",
            "receiver_id": "E",
            "amount": 9500,
            "timestamp": "2026-12-20 11:00:00",
            "status": "SUCCESS"
        },
        {
            "transaction_id": "T004",
            "sender_id": "D",
            "receiver_id": "F",
            "amount": 9600,
            "timestamp": "2026-12-20 11:10:00",
            "status": "SUCCESS"
        },
        {
            "transaction_id": "T005",
            "sender_id": "D",
            "receiver_id": "G",
            "amount": 9800,
            "timestamp": "2026-12-20 11:20:00",
            "status": "SUCCESS"
        }
    ])


def test_empty_transactions():
    df = sample_transactions().iloc[0:0]
    assert run_rule_checks(df) == []


def test_alerts_are_generated():
    df = sample_transactions()
    alerts = run_rule_checks(df)

    assert len(alerts) > 0


def test_alert_format():
    alerts = run_rule_checks(sample_transactions())

    for alert in alerts:
        assert "alert_id" in alert
        assert "rule_name" in alert
        assert "reason" in alert
        assert "evidence" in alert
        assert "involved_accounts" in alert
        assert "transaction_ids" in alert
