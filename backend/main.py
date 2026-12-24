"""Command-line entry point and orchestration for AML transaction analysis."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from fastapi import FastAPI

from backend.api.routes import DISCLAIMER, make_json_safe, router
from backend.detection.rule_engine import run_rule_checks
from backend.graph_analysis.graph_detector import run_graph_checks
from backend.ingestion.csv_reader import load_and_validate_csv
from backend.scoring.risk_engine import calculate_risk

DEFAULT_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"

app = FastAPI(
    title="AML Sentinel API",
    version="0.1.0",
    description=(
        "Backend-only hackathon prototype for synthetic financial transaction "
        f"monitoring.\n\n**Disclaimer:** {DISCLAIMER}"
    ),
)
app.include_router(router)


def run_backend_pipeline(csv_path: str | Path = DEFAULT_CSV_PATH) -> dict:
    """Ingest transactions and run rule checks, graph checks, and risk scoring.

    The returned dictionary contains only JSON-serializable report, alert,
    and account-risk values, with both detector families sharing a common
    alert shape.
    """
    clean_transactions, validation_report = load_and_validate_csv(csv_path)
    rule_alerts = run_rule_checks(clean_transactions)
    graph_alerts = run_graph_checks(clean_transactions)
    account_risks = calculate_risk(rule_alerts, graph_alerts)

    total_rows = int(validation_report.get("total_rows", len(clean_transactions)))
    valid_rows = int(validation_report.get("valid_rows", len(clean_transactions)))
    rejected_rows = int(validation_report.get("rejected_rows", max(0, total_rows - valid_rows)))

    return make_json_safe(
        {
            "input_file": Path(csv_path).name,
            "transactions_loaded": len(clean_transactions),
            "summary": {
                "total_transactions": total_rows,
                "valid_transactions": valid_rows,
                "rejected_transactions": rejected_rows,
                "total_alerts": len(rule_alerts) + len(graph_alerts),
            },
            "validation_report": validation_report,
            "rule_alerts": rule_alerts,
            "graph_alerts": graph_alerts,
            "alerts": [*rule_alerts, *graph_alerts],
            "account_risks": account_risks,
        }
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the backend pipeline from the command line and print JSON output."""
    parser = argparse.ArgumentParser(
        description="Validate transaction data and run AML detection checks."
    )
    parser.add_argument(
        "csv_path",
        nargs="?",
        default=DEFAULT_CSV_PATH,
        type=Path,
        help="CSV input path (defaults to data/sample_transactions.csv).",
    )
    args = parser.parse_args(argv)

    result = run_backend_pipeline(args.csv_path)
    print(json.dumps(result, indent=2))
    return 1 if result["validation_report"]["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
