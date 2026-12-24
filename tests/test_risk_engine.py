"""Unit tests for Person 4's risk scoring engine."""

from backend.scoring import (
    DEFAULT_MAX_SCORE,
    DEFAULT_RISK_LEVEL_THRESHOLDS,
    DEFAULT_SEVERITY_WEIGHTS,
    calculate_risk,
    get_risk_level,
)


def _make_alert(
    alert_id: str,
    severity: str,
    involved_accounts: list[str],
    source: str = "rule",
    reason: str = "Demo alert reason",
    rule_name: str = "demo_rule",
) -> dict:
    return {
        "alert_id": alert_id,
        "source": source,
        "rule_name": rule_name,
        "severity": severity,
        "involved_accounts": involved_accounts,
        "transaction_ids": ["TXN-001"],
        "reason": reason,
        "evidence": {"demo": True},
    }


def test_empty_alerts_returns_empty_list() -> None:
    assert calculate_risk([], []) == []


def test_only_rule_alerts() -> None:
    rule_alerts = [
        _make_alert("RULE-0001", "HIGH", ["ACC001"], source="rule", reason="Large transfer"),
    ]
    assert calculate_risk(rule_alerts, []) == [
        {
            "account_id": "ACC001",
            "risk_score": 35,
            "risk_level": "MEDIUM",
            "alert_count": 1,
            "alert_ids": ["RULE-0001"],
            "reasons": ["Large transfer"],
        }
    ]


def test_only_graph_alerts() -> None:
    graph_alerts = [
        _make_alert("GRAPH-0001", "CRITICAL", ["ACC002"], source="graph", reason="Circular flow"),
    ]
    assert calculate_risk([], graph_alerts) == [
        {
            "account_id": "ACC002",
            "risk_score": 50,
            "risk_level": "MEDIUM",
            "alert_count": 1,
            "alert_ids": ["GRAPH-0001"],
            "reasons": ["Circular flow"],
        }
    ]


def test_duplicate_alert_not_double_counted_and_score_capped() -> None:
    alerts = [
        _make_alert("RULE-0001", "HIGH", ["ACC001", "ACC001"], reason="First"),
        _make_alert("RULE-0001", "HIGH", ["ACC001"], reason="Duplicate"),
        _make_alert("RULE-0002", "CRITICAL", ["ACC001"], reason="Second"),
        _make_alert("GRAPH-0001", "CRITICAL", ["ACC001"], source="graph", reason="Third"),
    ]
    result = calculate_risk(alerts[:3], alerts[3:])
    assert len(result) == 1
    assert result[0]["account_id"] == "ACC001"
    assert result[0]["risk_score"] == 100
    assert result[0]["risk_level"] == "CRITICAL"
    assert result[0]["alert_count"] == 3
    assert result[0]["alert_ids"] == ["RULE-0001", "RULE-0002", "GRAPH-0001"]


def test_deterministic_and_sorted() -> None:
    rule_alerts = [
        _make_alert("RULE-0001", "LOW", ["ACC_B"], reason="Low"),
        _make_alert("RULE-0002", "HIGH", ["ACC_A"], reason="High"),
    ]
    graph_alerts = [
        _make_alert("GRAPH-0001", "MEDIUM", ["ACC_C"], source="graph", reason="Mid"),
    ]
    first = calculate_risk(rule_alerts, graph_alerts)
    second = calculate_risk(rule_alerts, graph_alerts)
    assert first == second
    assert [item["account_id"] for item in first] == ["ACC_A", "ACC_C", "ACC_B"]


def test_defaults_and_levels() -> None:
    assert DEFAULT_SEVERITY_WEIGHTS == {
        "LOW": 10,
        "MEDIUM": 20,
        "HIGH": 35,
        "CRITICAL": 50,
    }
    assert DEFAULT_MAX_SCORE == 100
    assert DEFAULT_RISK_LEVEL_THRESHOLDS == (
        (80, "CRITICAL"),
        (60, "HIGH"),
        (30, "MEDIUM"),
        (0, "LOW"),
    )
    assert get_risk_level(85) == "CRITICAL"
    assert get_risk_level(60) == "HIGH"
    assert get_risk_level(30) == "MEDIUM"
    assert get_risk_level(10) == "LOW"
