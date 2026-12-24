"""Command-line entry point and orchestration for AML transaction analysis."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from backend.detection.rule_engine import run_rule_checks
from backend.graph_analysis.graph_detector import run_graph_checks
from backend.ingestion.csv_reader import load_and_validate_csv

DEFAULT_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"


def run_backend_pipeline(csv_path: str | Path = DEFAULT_CSV_PATH) -> dict:
    """Ingest transactions and run both rule-based and graph-based checks.

    The returned dictionary contains only JSON-serializable report and alert
    values, with both detector families sharing a common alert shape.
    """
    clean_transactions, validation_report = load_and_validate_csv(csv_path)
    rule_alerts = run_rule_checks(clean_transactions)
    graph_alerts = run_graph_checks(clean_transactions)

    return {
        "input_file": Path(csv_path).name,
        "transactions_loaded": len(clean_transactions),
        "validation_report": validation_report,
        "rule_alerts": rule_alerts,
        "graph_alerts": graph_alerts,
        "alerts": [*rule_alerts, *graph_alerts],
    }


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
