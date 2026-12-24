"""End-to-end coverage for ingestion, rule checks, and graph checks."""

from pathlib import Path

from backend.main import run_backend_pipeline

SAMPLE_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"


def test_sample_csv_flows_through_the_complete_pipeline() -> None:
    result = run_backend_pipeline(SAMPLE_CSV_PATH)

    assert result["transactions_loaded"] == 46
    assert result["validation_report"]["total_rows"] == 50
    assert result["validation_report"]["rejected_rows"] == 4
    assert result["validation_report"]["errors"] == []
    assert result["alerts"] == result["rule_alerts"] + result["graph_alerts"]

    rule_names = {alert["rule_name"] for alert in result["rule_alerts"]}
    assert {
        "RAPID_FUND_MOVEMENT",
        "HIGH_TRANSACTION_FREQUENCY",
        "STRUCTURING_INDICATOR",
        "DORMANT_TO_ACTIVE",
    }.issubset(rule_names)

    graph_names = {alert["rule_name"] for alert in result["graph_alerts"]}
    assert {"circular_flow", "pass_through"}.issubset(graph_names)

    for alert in result["alerts"]:
        assert alert["source"] in {"rule", "graph"}
        assert alert["alert_id"]
        assert alert["transaction_ids"]


def test_pipeline_reports_file_errors_without_running_alerts(tmp_path: Path) -> None:
    result = run_backend_pipeline(tmp_path / "missing.csv")

    assert result["transactions_loaded"] == 0
    assert result["validation_report"]["errors"]
    assert result["rule_alerts"] == []
    assert result["graph_alerts"] == []
    assert result["alerts"] == []
