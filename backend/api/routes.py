"""API route definitions for AML Sentinel (Person 4 — Day 2).

Execution order for POST /analyze:
1. Person 1: backend.ingestion.load_and_validate_csv(file_path)
2. Person 2: backend.detection.run_rule_checks(clean_df)
3. Person 3: backend.graph_analysis.run_graph_checks(clean_df)
4. Person 4: backend.scoring.calculate_risk(rule_alerts, graph_alerts)
5. Combine results into a JSON-safe response.
"""

from __future__ import annotations

import logging
import math
import os
import tempfile
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from backend.api.schemas import AnalyzeResponse, HealthResponse
from backend.scoring import calculate_risk

logger = logging.getLogger(__name__)
router = APIRouter()

DISCLAIMER = (
    "Demonstration prototype using synthetic data and demo risk weights "
    "(not regulatory standards). Results highlight patterns for review and "
    "do not prove money laundering or make enforcement decisions."
)


def make_json_safe(value: Any) -> Any:
    """Recursively convert pandas/NumPy/missing values into JSON-safe Python types."""
    if value is None:
        return None
    if isinstance(value, dict):
        return {str(k): make_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [make_json_safe(item) for item in value]
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        float_val = float(value)
        return None if (math.isnan(float_val) or math.isinf(float_val)) else float_val
    if isinstance(value, np.ndarray):
        return make_json_safe(value.tolist())
    if isinstance(value, float):
        return None if (math.isnan(value) or math.isinf(value)) else value
    if isinstance(value, (str, int, bool)):
        return value
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


def get_pipeline_functions() -> dict[str, Callable[..., Any]]:
    """Load all four module public functions lazily without altering teammate code."""
    missing: list[str] = []

    try:
        from backend.ingestion import load_and_validate_csv
    except ImportError:
        load_and_validate_csv = None
        missing.append("Person 1: backend.ingestion.load_and_validate_csv")

    try:
        from backend.detection import run_rule_checks
    except ImportError:
        run_rule_checks = None
        missing.append("Person 2: backend.detection.run_rule_checks")

    try:
        from backend.graph_analysis import run_graph_checks
    except ImportError:
        run_graph_checks = None
        missing.append("Person 3: backend.graph_analysis.run_graph_checks")

    if missing:
        raise HTTPException(
            status_code=501,
            detail={
                "error": "One or more teammate modules are missing.",
                "missing_modules": missing,
            },
        )

    return {
        "load_and_validate_csv": load_and_validate_csv,
        "run_rule_checks": run_rule_checks,
        "run_graph_checks": run_graph_checks,
        "calculate_risk": calculate_risk,
    }


def _sanitize_error_message(message: str, temp_path: str | None) -> str:
    """Remove temporary local file paths from public-facing validation errors."""
    if temp_path:
        message = message.replace(temp_path, "uploaded CSV")
        message = message.replace(os.path.basename(temp_path), "uploaded CSV")
    return message


@router.get("/", response_model=HealthResponse)
def read_root() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "AML Sentinel backend running"}


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_transactions(
    file: UploadFile = File(..., description="Synthetic transaction CSV file."),
    pipeline: dict[str, Callable[..., Any]] = Depends(get_pipeline_functions),
) -> dict[str, Any]:
    """Analyze an uploaded transaction CSV across all four AML Sentinel modules."""
    raw_filename = file.filename or ""
    safe_filename = os.path.basename(raw_filename)
    if not safe_filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Please upload a .csv file.",
        )

    try:
        content = await file.read()
    except Exception as exc:
        logger.exception("Failed to read uploaded file.")
        raise HTTPException(
            status_code=400,
            detail="Could not read the uploaded CSV file.",
        ) from exc

    if not content.strip():
        raise HTTPException(
            status_code=400,
            detail="Uploaded CSV file is empty.",
        )

    temp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", suffix=".csv", delete=False
        ) as temp_file:
            temp_file.write(content)
            temp_path = temp_file.name

        # STEP 1: Person 1 — CSV ingestion and validation.
        try:
            clean_df, validation_report = pipeline["load_and_validate_csv"](temp_path)
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"CSV validation failed: {_sanitize_error_message(str(exc), temp_path)}",
            ) from exc
        except Exception as exc:
            logger.exception("Unexpected error in ingestion module.")
            raise HTTPException(
                status_code=500,
                detail="Unexpected error while validating the CSV file.",
            ) from exc

        # STEP 2: Person 2 — Rule-based transaction detection.
        try:
            rule_alerts = pipeline["run_rule_checks"](clean_df)
        except Exception as exc:
            logger.exception("Unexpected error in rule detection module.")
            raise HTTPException(
                status_code=500,
                detail="Unexpected error while running rule-based checks.",
            ) from exc

        if not isinstance(rule_alerts, list):
            raise HTTPException(
                status_code=500,
                detail="Rule detection module returned an invalid response format.",
            )

        # STEP 3: Person 3 — Graph analysis.
        try:
            graph_alerts = pipeline["run_graph_checks"](clean_df)
        except Exception as exc:
            logger.exception("Unexpected error in graph analysis module.")
            raise HTTPException(
                status_code=500,
                detail="Unexpected error while running graph analysis checks.",
            ) from exc

        if not isinstance(graph_alerts, list):
            raise HTTPException(
                status_code=500,
                detail="Graph analysis module returned an invalid response format.",
            )

        # STEP 4: Person 4 — Account risk scoring.
        try:
            account_risks = pipeline["calculate_risk"](rule_alerts, graph_alerts)
        except ValueError as exc:
            logger.exception("Risk scoring failed on invalid alert format.")
            raise HTTPException(
                status_code=500,
                detail="Unexpected alert format received by risk scoring module.",
            ) from exc
        except Exception as exc:
            logger.exception("Unexpected error in risk scoring module.")
            raise HTTPException(
                status_code=500,
                detail="Unexpected error while calculating account risk scores.",
            ) from exc

        # STEP 5: Normalize to JSON-safe Python values and assemble response.
        safe_validation = make_json_safe(
            validation_report if isinstance(validation_report, dict) else {"report": validation_report}
        )
        if temp_path and safe_validation.get("file_name") == os.path.basename(temp_path):
            safe_validation["file_name"] = safe_filename

        safe_rule_alerts = make_json_safe(rule_alerts)
        safe_graph_alerts = make_json_safe(graph_alerts)
        safe_account_risks = make_json_safe(account_risks)

        valid_tx = int(safe_validation.get("valid_rows", len(clean_df) if hasattr(clean_df, "__len__") else 0))
        total_tx = int(safe_validation.get("total_rows", valid_tx))
        rejected_tx = max(0, total_tx - valid_tx)

        return {
            "project": "AML Sentinel",
            "status": "completed",
            "summary": {
                "total_transactions": total_tx,
                "valid_transactions": valid_tx,
                "rejected_transactions": rejected_tx,
                "total_alerts": len(safe_rule_alerts) + len(safe_graph_alerts),
            },
            "validation": safe_validation,
            "rule_alerts": safe_rule_alerts,
            "graph_alerts": safe_graph_alerts,
            "account_risks": safe_account_risks,
        }
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
