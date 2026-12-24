"""Integration tests for the AML Sentinel FastAPI application."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from backend.api.routes import get_pipeline_functions, make_json_safe
from backend.main import app
from backend.scoring import calculate_risk

client = TestClient(app)
SAMPLE_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"
CSV_HEADER = "transaction_id,sender_id,receiver_id,amount,timestamp,transaction_type,currency,status\n"


def test_health_endpoint() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "AML Sentinel backend running"}


def test_docs_endpoint() -> None:
    response = client.get("/docs")
    assert response.status_code == 200
    assert "AML Sentinel API" in response.text


def test_analyze_sample_csv_end_to_end() -> None:
    sample_bytes = SAMPLE_CSV_PATH.read_bytes()
    response = client.post(
        "/analyze",
        files={"file": ("sample_transactions.csv", sample_bytes, "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()

    assert body["project"] == "AML Sentinel"
    assert body["status"] == "completed"
    assert body["summary"]["total_transactions"] == 50
    assert body["summary"]["valid_transactions"] == 46
    assert body["summary"]["rejected_transactions"] == 4
    assert body["summary"]["total_alerts"] == len(body["rule_alerts"]) + len(body["graph_alerts"])

    assert body["validation"]["errors"] == []
    assert len(body["rule_alerts"]) >= 4
    assert len(body["graph_alerts"]) == 2
    assert len(body["account_risks"]) > 0

    for risk in body["account_risks"]:
        assert 0 <= risk["risk_score"] <= 100
        assert risk["alert_count"] == len(risk["alert_ids"])


def test_analyze_clean_csv_no_alerts() -> None:
    csv_bytes = (
        CSV_HEADER
        + "T1,A1,A2,100.00,2026-12-01 10:00:00,UPI,INR,SUCCESS\n"
        + "T2,A3,A4,250.00,2026-12-01 11:00:00,UPI,INR,SUCCESS\n"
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


def test_analyze_missing_column_returns_400_without_path_leak() -> None:
    csv_bytes = (
        "transaction_id,sender_id,receiver_id,amount,timestamp,transaction_type,currency\n"
        "T1,A1,A2,100.00,2026-12-01 10:00:00,UPI,INR\n"
    ).encode("utf-8")
    response = client.post(
        "/analyze",
        files={"file": ("bad.csv", csv_bytes, "text/csv")},
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "status" in detail
    assert "AppData" not in detail
    assert "\\temp\\" not in detail.lower()


def test_analyze_rejects_empty_and_non_csv_uploads() -> None:
    empty = client.post("/analyze", files={"file": ("empty.csv", b"", "text/csv")})
    assert empty.status_code == 400

    wrong_ext = client.post("/analyze", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert wrong_ext.status_code == 400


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
    decoded = json.loads(json.dumps(make_json_safe(payload)))
    assert decoded == {
        "ts": "2026-12-01T10:00:00+00:00",
        "np_int": 42,
        "np_float": 12.5,
        "np_nan": None,
        "np_bool": True,
        "pd_na": None,
        "arr": [1, 2, 3],
    }


def test_unexpected_error_hides_internal_details() -> None:
    def exploding_rule_check(_df: pd.DataFrame):
        raise RuntimeError("C:\\secret\\internal\\path\\boom")

    app.dependency_overrides[get_pipeline_functions] = lambda: {
        "load_and_validate_csv": lambda _p: (
            pd.DataFrame(),
            {"total_rows": 0, "valid_rows": 0, "rejected_rows": 0, "rejected_records": [], "errors": []},
        ),
        "run_rule_checks": exploding_rule_check,
        "run_graph_checks": lambda _df: [],
        "calculate_risk": calculate_risk,
    }
    try:
        response = client.post(
            "/analyze",
            files={"file": ("ok.csv", b"transaction_id\nT1\n", "text/csv")},
        )
        assert response.status_code == 500
        detail = response.json()["detail"]
        assert "secret" not in detail
        assert "Traceback" not in detail
    finally:
        app.dependency_overrides.clear()
