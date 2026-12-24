"""Unit tests for Person 4's risk scoring engine (Day 1)."""

import pytest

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
    """Edge case 1: no rule alerts and no graph alerts."""
    assert calculate_risk([], []) == []


def test_only_rule_alerts() -> None:
    """Edge case 2: only rule alerts."""
    rule_alerts = [
        _make_alert("RULE-0001", "HIGH", ["ACC001"], source="rule", reason="Large transfer"),
    ]
    result = calculate_risk(rule_alerts, [])
    assert result == [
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
    """Edge case 3: only graph alerts."""
    graph_alerts = [
        _make_alert("GRAPH-0001", "CRITICAL", ["ACC002"], source="graph", reason="Circular flow"),
    ]
    result = calculate_risk([], graph_alerts)
    assert result == [
        {
            "account_id": "ACC002",
            "risk_score": 50,
            "risk_level": "MEDIUM",
            "alert_count": 1,
            "alert_ids": ["GRAPH-0001"],
            "reasons": ["Circular flow"],
        }
    ]


def test_default_severity_weights_and_risk_levels() -> None:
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

    rule_alerts = [
        _make_alert("R-LOW", "LOW", ["ACC-LOW"]),
        _make_alert("R-MED", "MEDIUM", ["ACC-MED"]),
        _make_alert("R-HIGH", "HIGH", ["ACC-HIGH"]),
        _make_alert("R-CRIT", "CRITICAL", ["ACC-CRIT"]),
    ]
    result = calculate_risk(rule_alerts, [])
    by_account = {item["account_id"]: item for item in result}

    assert by_account["ACC-LOW"]["risk_score"] == 10
    assert by_account["ACC-LOW"]["risk_level"] == "LOW"

    assert by_account["ACC-MED"]["risk_score"] == 20
    assert by_account["ACC-MED"]["risk_level"] == "LOW"

    assert by_account["ACC-HIGH"]["risk_score"] == 35
    assert by_account["ACC-HIGH"]["risk_level"] == "MEDIUM"

    assert by_account["ACC-CRIT"]["risk_score"] == 50
    assert by_account["ACC-CRIT"]["risk_level"] == "MEDIUM"


def test_multiple_alerts_one_account_and_one_alert_multiple_accounts() -> None:
    """Edge cases 4 and 5: combined scoring, multiple accounts, descending sort."""
    rule_alerts = [
        _make_alert("RULE-0001", "HIGH", ["ACC-1", "ACC-2"], source="rule", reason="Rapid fund movement"),
    ]
    graph_alerts = [
        _make_alert("GRAPH-0001", "MEDIUM", ["ACC-1"], source="graph", reason="Potential circular flow"),
        _make_alert("GRAPH-0002", "LOW", ["ACC-3"], source="graph", reason="Fan-out pattern"),
    ]
    result = calculate_risk(rule_alerts, graph_alerts)

    assert [item["account_id"] for item in result] == ["ACC-1", "ACC-2", "ACC-3"]
    assert result[0] == {
        "account_id": "ACC-1",
        "risk_score": 55,
        "risk_level": "MEDIUM",
        "alert_count": 2,
        "alert_ids": ["RULE-0001", "GRAPH-0001"],
        "reasons": ["Rapid fund movement", "Potential circular flow"],
    }
    assert result[1]["risk_score"] == 35
    assert result[2]["risk_score"] == 10


def test_duplicate_alert_not_counted_twice_for_same_account() -> None:
    """Edge case 6: duplicate alert IDs across lists and repeated accounts."""
    rule_alerts = [
        _make_alert("DUP-1", "HIGH", ["ACC-1", "ACC-1"], source="rule", reason="Same alert twice"),
    ]
    graph_alerts = [
        _make_alert("DUP-1", "CRITICAL", ["ACC-1", "ACC-2"], source="graph", reason="Duplicate ID"),
    ]
    result = calculate_risk(rule_alerts, graph_alerts)
    by_account = {item["account_id"]: item for item in result}

    # ACC-1 only counts DUP-1 once (35 from its first occurrence).
    assert by_account["ACC-1"]["risk_score"] == 35
    assert by_account["ACC-1"]["alert_count"] == 1
    assert by_account["ACC-1"]["alert_ids"] == ["DUP-1"]

    # ACC-2 has not seen DUP-1 yet, so it gets scored once.
    assert by_account["ACC-2"]["risk_score"] == 50
    assert by_account["ACC-2"]["alert_count"] == 1


def test_score_capped_at_100() -> None:
    """Edge case 7: total points exceeding 100 are capped at 100."""
    rule_alerts = [
        _make_alert("R-1", "CRITICAL", ["ACC-1"]),
        _make_alert("R-2", "CRITICAL", ["ACC-1"]),
    ]
    graph_alerts = [
        _make_alert("G-1", "HIGH", ["ACC-1"], source="graph"),
    ]
    result = calculate_risk(rule_alerts, graph_alerts)
    assert result[0]["risk_score"] == 100
    assert result[0]["risk_level"] == "CRITICAL"
    assert result[0]["alert_count"] == 3


def test_configurable_weights() -> None:
    custom_weights = {"LOW": 5, "MEDIUM": 15, "HIGH": 40, "CRITICAL": 80}
    result = calculate_risk(
        [_make_alert("R-1", "CRITICAL", ["ACC-1"])],
        [],
        severity_weights=custom_weights,
    )
    assert result[0]["risk_score"] == 80
    assert result[0]["risk_level"] == "CRITICAL"


def test_get_risk_level_boundaries() -> None:
    assert get_risk_level(0) == "LOW"
    assert get_risk_level(29) == "LOW"
    assert get_risk_level(30) == "MEDIUM"
    assert get_risk_level(59) == "MEDIUM"
    assert get_risk_level(60) == "HIGH"
    assert get_risk_level(79) == "HIGH"
    assert get_risk_level(80) == "CRITICAL"
    assert get_risk_level(100) == "CRITICAL"


@pytest.mark.parametrize(
    "bad_alert",
    [
        "not-a-dict",                                                        # wrong type
        {},                                                                  # edge case 10: empty dict
        {"severity": "LOW", "involved_accounts": ["ACC-1"]},                 # missing alert_id
        {"alert_id": "A-0", "involved_accounts": ["ACC-1"]},                 # edge case 8: missing severity
        {"alert_id": "A-1", "severity": "EXTREME", "involved_accounts": ["ACC-1"]},  # edge case 8: invalid severity
        {"alert_id": "A-2", "severity": "LOW"},                              # edge case 9: missing involved_accounts
        {"alert_id": "A-3", "severity": "LOW", "involved_accounts": "ACC-1"},        # involved_accounts not a list
        {"alert_id": "A-4", "severity": "LOW", "involved_accounts": [""]},           # blank account ID
    ],
)
def test_invalid_alert_raises_value_error(bad_alert: object) -> None:
    """Edge cases 8, 9, and 10: invalid or incomplete alerts raise ValueError."""
    with pytest.raises(ValueError):
        calculate_risk([bad_alert], [])  # type: ignore[list-item]
