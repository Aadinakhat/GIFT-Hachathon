
from backend.detection.rules import (
    detect_rapid_movement,
    detect_high_frequency,
    detect_structuring,
    detect_dormant_to_active
)


def run_rule_checks(transactions):

    if transactions.empty:
        return []

    detectors = [
        detect_rapid_movement,
        detect_high_frequency,
        detect_structuring,
        detect_dormant_to_active
    ]

    alerts = []

    for detector in detectors:
        alerts.extend(detector(transactions))

    for index, alert in enumerate(alerts, start=1):
        alert["alert_id"] = f"RULE-{index:04d}"

    return alerts
