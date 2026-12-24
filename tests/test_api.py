"""API integration tests for AML Sentinel (Person 4 — Day 2)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from backend.api.routes import get_pipeline_functions, make_json_safe
from backend.main import app
from backend.scoring import calculate_risk

client = TestClient(app)

CSV_HEADER = (
    "transaction_id,sender_id,receiver_id,amount,timestamp,"
    "transaction_type,currency,status\n"
)


def test_health_check() -> None:
    """1. GET / health check."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "AML Sentinel backend running"}


def test_docs_endpoint_available() -> None:
    response = client.get("/docs")
    assert response.status_code == 200
    assert "AML Sentinel API" in response.text


def test_valid_csv_analysis() -> None:
    """2. Valid CSV analysis using the real end-to-end pipeline."""
    sample_csv = Path("data/synthetic_transactions.csv").read_bytes()

    response = client.post(
        "/analyze",
        files={"file": ("synthetic_transactions.csv", sample_csv, "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()

    assert set(body.keys()) == {
        "project",
        "status",
        "summary",
        "validation",
        "rule_alerts",
        "graph_alerts",
        "account_risks",
    }
    assert body["project"] == "AML Sentinel"
    assert body["status"] == "completed"
    assert body["summary"]["total_transactions"] == 5
    assert body["summary"]["valid_transactions"] == 5
    assert body["summary"]["rejected_transactions"] == 0
    assert body["summary"]["total_alerts"] == len(body["rule_alerts"]) + len(
        body["graph_alerts"]
    )
    # Temp file name must not leak into validation report.
    assert body["validation"]["file_name"] == "synthetic_transactions.csv"


def test_invalid_csv_cases() -> None:
    """3. Invalid CSV (missing file, non-CSV extension, empty, unreadable bytes)."""
    missing_file_resp = client.post("/analyze")
    assert missing_file_resp.status_code == 422

    non_csv_resp = client.post(
        "/analyze",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert non_csv_resp.status_code == 400

    empty_resp = client.post(
        "/analyze",
        files={"file": ("empty.csv", b"   \n", "text/csv")},
    )
    assert empty_resp.status_code == 400

    unreadable_resp = client.post(
        "/analyze",
        files={"file": ("corrupt.csv", b"\xff\xfe\x00\x00\x80\x81", "text/csv")},
    )
    assert unreadable_resp.status_code == 400


def test_missing_required_columns() -> None:
    """4. Missing required columns returns HTTP 400 without exposing local paths."""
    response = client.post(
        "/analyze",
        files={"file": ("bad.csv", b"transaction_id,amount\nTX-1,100\n", "text/csv")},
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "Missing required CSV columns" in detail
    assert "AppData" not in detail
    assert "\\temp\\" not in detail.lower()


def test_csv_with_no_alerts() -> None:
    """5. Normal low-value transactions produce zero alerts and empty risks."""
    csv_bytes = (
        CSV_HEADER
        + "TX-1,ACC-A,ACC-B,100.00,2026-12-01T10:00:00Z,PAYMENT,USD,COMPLETED\n"
        + "TX-2,ACC-C,ACC-D,250.00,2026-12-01T11:00:00Z,PAYMENT,USD,COMPLETED\n"
    ).encode("utf-8")

    response = client.post(
        "/analyze",
        files={"file": ("clean.csv", csv_bytes, "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["summary"] == {
        "total_transactions": 2,
        "valid_transactions": 2,
        "rejected_transactions": 0,
        "total_alerts": 0,
    }
    assert body["rule_alerts"] == []
    assert body["graph_alerts"] == []
    assert body["account_risks"] == []


def test_csv_with_rule_alerts_only() -> None:
    """6. Suspicious rule alert without any graph pattern."""
    csv_bytes = (
        CSV_HEADER
        + "TX-1,ACC-1,ACC-2,25000.00,2026-12-01T10:00:00Z,WIRE,USD,COMPLETED\n"
    ).encode("utf-8")

    response = client.post(
        "/analyze",
        files={"file": ("rule_only.csv", csv_bytes, "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["rule_alerts"]) == 1
    assert body["rule_alerts"][0]["rule_name"] == "large_transaction"
    assert body["graph_alerts"] == []
    assert body["summary"]["total_alerts"] == 1
    assert body["account_risks"][0]["risk_score"] == 35


def test_csv_with_graph_alerts_only() -> None:
    """7. Low-value circular flow triggers graph alert only."""
    csv_bytes = (
        CSV_HEADER
        + "TX-1,ACC-X,ACC-Y,500.00,2026-12-01T10:00:00Z,TRANSFER,USD,COMPLETED\n"
        + "TX-2,ACC-Y,ACC-Z,500.00,2026-12-01T11:00:00Z,TRANSFER,USD,COMPLETED\n"
        + "TX-3,ACC-Z,ACC-X,500.00,2026-12-01T12:00:00Z,TRANSFER,USD,COMPLETED\n"
    ).encode("utf-8")

    response = client.post(
        "/analyze",
        files={"file": ("graph_only.csv", csv_bytes, "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["rule_alerts"] == []
    assert len(body["graph_alerts"]) == 1
    assert body["graph_alerts"][0]["rule_name"] == "circular_flow_cycle"
    assert body["summary"]["total_alerts"] == 1
    assert all(acc["risk_score"] == 50 for acc in body["account_risks"])


def test_combined_risk_scoring_response() -> None:
    """8. Combined rule + graph alerts accumulate into account_risks properly."""
    sample_csv = Path("data/synthetic_transactions.csv").read_bytes()

    response = client.post(
        "/analyze",
        files={"file": ("synthetic_transactions.csv", sample_csv, "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()

    assert len(body["rule_alerts"]) == 5
    assert len(body["graph_alerts"]) == 1
    assert body["summary"]["total_alerts"] == 6
    assert body["account_risks"][0]["account_id"] == "ACC-101"
    assert body["account_risks"][0]["risk_score"] == 100
    assert body["account_risks"][0]["risk_level"] == "CRITICAL"
    flagged_ids = {item["account_id"] for item in body["account_risks"]}
    assert "ACC-200" not in flagged_ids
    assert "ACC-201" not in flagged_ids


def test_json_serialization_helper() -> None:
    payload = {
        "ts": pd.Timestamp("2026-12-01T10:00:00Z"),
        "np_int": np.int64(42),
        "np_float": np.float64(12.5),
        "np_nan": np.float64("nan"),
        "np_bool": np.bool_(True),
        "pd_na": pd.NA,
        "arr": np.array([1, 2, 3]),
    }
    safe = make_json_safe(payload)
    encoded = json.dumps(safe)
    decoded = json.loads(encoded)
    assert decoded == {
        "ts": "2026-12-01T10:00:00+00:00",
        "np_int": 42,
        "np_float": 12.5,
        "np_nan": None,
        "np_bool": True,
        "pd_na": None,
        "arr": [1, 2, 3],
    }


def test_unexpected_module_error_hides_internal_details() -> None:
    def exploding_rule_check(_df: pd.DataFrame):
        raise RuntimeError("C:\\secret\\internal\\path\\boom")

    app.dependency_overrides[get_pipeline_functions] = lambda: {
        "load_and_validate_csv": lambda _p: (
            pd.DataFrame(),
            {"total_rows": 0, "valid_rows": 0, "invalid_rows": 0, "duplicate_rows_removed": 0},
        ),
        "run_rule_checks": exploding_rule_check,
        "run_graph_checks": lambda _df: [],
        "calculate_risk": calculate_risk,
    }
    try:
        response = client.post(
            "/analyze",
            files={"file": ("ok.csv", b"transaction_id\nTX-1\n", "text/csv")},
        )
        assert response.status_code == 500
        detail = response.json()["detail"]
        assert "secret" not in detail
        assert "Traceback" not in detail
    finally:
        app.dependency_overrides.clear()
