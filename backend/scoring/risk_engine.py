"""Risk scoring engine for AML Sentinel (Person 4).

NOTE:
The severity weights and risk-level thresholds in this module are
demonstration values for a hackathon prototype, NOT regulatory standards.
Calculated risk scores only prioritize synthetic/demo alerts for review;
they do not prove money laundering or make enforcement decisions.
"""

from __future__ import annotations

from typing import Any

# Default demonstration weights (points per unique alert severity).
DEFAULT_SEVERITY_WEIGHTS: dict[str, int] = {
    "LOW": 10,
    "MEDIUM": 20,
    "HIGH": 35,
    "CRITICAL": 50,
}

# Maximum possible risk score for any single account.
DEFAULT_MAX_SCORE: int = 100

# Demonstration thresholds mapping a numeric score (0-100) to a risk label.
DEFAULT_RISK_LEVEL_THRESHOLDS: tuple[tuple[int, str], ...] = (
    (80, "CRITICAL"),
    (60, "HIGH"),
    (30, "MEDIUM"),
    (0, "LOW"),
)


def get_risk_level(
    score: int,
    thresholds: tuple[tuple[int, str], ...] = DEFAULT_RISK_LEVEL_THRESHOLDS,
) -> str:
    """Convert a numeric risk score into a risk level label."""
    for min_score, level in thresholds:
        if score >= min_score:
            return level
    return "LOW"


def calculate_risk(
    rule_alerts: list[dict[str, Any]],
    graph_alerts: list[dict[str, Any]],
    severity_weights: dict[str, int] | None = None,
    max_score: int = DEFAULT_MAX_SCORE,
) -> list[dict[str, Any]]:
    """Calculate per-account risk scores from rule and graph alerts.

    Args:
        rule_alerts: List of alert dictionaries from Person 2's
            ``run_rule_checks()``.
        graph_alerts: List of alert dictionaries from Person 3's
            ``run_graph_checks()``.
        severity_weights: Optional custom mapping of severity level names
            (LOW, MEDIUM, HIGH, CRITICAL) to integer point values. Defaults
            to ``DEFAULT_SEVERITY_WEIGHTS``.
        max_score: Upper cap for an account's risk score (default: 100).

    Returns:
        A list of account-risk dictionaries sorted by ``risk_score``
        descending, then ``account_id`` ascending. Returns an empty list
        if there are no alerts.
    """
    combined_alerts = list(rule_alerts) + list(graph_alerts)
    if not combined_alerts:
        return []

    weights = dict(DEFAULT_SEVERITY_WEIGHTS)
    if severity_weights is not None:
        weights = {k.strip().upper(): int(v) for k, v in severity_weights.items()}

    # Track accumulated risk data for each account_id.
    account_data: dict[str, dict[str, Any]] = {}

    for index, alert in enumerate(combined_alerts):
        if not isinstance(alert, dict):
            raise ValueError(
                f"Alert at index {index} must be a dictionary, got {type(alert).__name__}."
            )

        alert_id = alert.get("alert_id")
        if not isinstance(alert_id, str) or not alert_id.strip():
            raise ValueError(
                f"Alert at index {index} is missing a valid string 'alert_id'."
            )
        alert_id = alert_id.strip()

        raw_severity = alert.get("severity")
        if not isinstance(raw_severity, str) or not raw_severity.strip():
            raise ValueError(
                f"Alert '{alert_id}' is missing a valid string 'severity'."
            )
        severity = raw_severity.strip().upper()
        if severity not in weights:
            valid = ", ".join(weights.keys())
            raise ValueError(
                f"Alert '{alert_id}' has unknown severity '{raw_severity}'. "
                f"Expected one of: {valid}."
            )

        involved_accounts = alert.get("involved_accounts")
        if not isinstance(involved_accounts, list):
            raise ValueError(
                f"Alert '{alert_id}' must have 'involved_accounts' as a list."
            )

        points = weights[severity]
        reason = alert.get("reason")
        reason_text = reason.strip() if isinstance(reason, str) else ""

        for raw_account in involved_accounts:
            if not isinstance(raw_account, str) or not raw_account.strip():
                raise ValueError(
                    f"Alert '{alert_id}' contains an invalid account id: {raw_account!r}."
                )
            account_id = raw_account.strip()

            if account_id not in account_data:
                account_data[account_id] = {
                    "raw_score": 0,
                    "seen_alert_ids": set(),
                    "alert_ids": [],
                    "reasons": [],
                }

            entry = account_data[account_id]

            # Never count the same alert more than once for the same account.
            if alert_id in entry["seen_alert_ids"]:
                continue

            entry["seen_alert_ids"].add(alert_id)
            entry["raw_score"] += points
            entry["alert_ids"].append(alert_id)
            if reason_text:
                entry["reasons"].append(reason_text)

    results: list[dict[str, Any]] = []
    for account_id, entry in account_data.items():
        capped_score = min(entry["raw_score"], max_score)
        results.append(
            {
                "account_id": account_id,
                "risk_score": capped_score,
                "risk_level": get_risk_level(capped_score),
                "alert_count": len(entry["alert_ids"]),
                "alert_ids": entry["alert_ids"],
                "reasons": entry["reasons"],
            }
        )

    # Sort highest risk first; break ties alphabetically by account_id.
    results.sort(key=lambda item: (-item["risk_score"], item["account_id"]))
    return results
