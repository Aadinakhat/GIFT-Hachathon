"""Pydantic response schemas for the AML Sentinel API (Person 4 — Day 2)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response returned by GET /."""

    status: str = "AML Sentinel backend running"


class Alert(BaseModel):
    """Common alert format shared by Person 2 (rules) and Person 3 (graph)."""

    alert_id: str
    source: str
    rule_name: str
    severity: str
    involved_accounts: list[str]
    transaction_ids: list[str]
    reason: str
    evidence: dict[str, Any] = Field(default_factory=dict)


class AccountRisk(BaseModel):
    """Risk summary calculated for a single account by Person 4."""

    account_id: str
    risk_score: int = Field(ge=0, le=100)
    risk_level: str
    alert_count: int = Field(ge=0)
    alert_ids: list[str]
    reasons: list[str]


class AnalysisSummary(BaseModel):
    """High-level counts summarizing an analysis run."""

    total_transactions: int = Field(ge=0)
    valid_transactions: int = Field(ge=0)
    rejected_transactions: int = Field(ge=0)
    total_alerts: int = Field(ge=0)


class AnalyzeResponse(BaseModel):
    """Combined JSON response returned by POST /analyze."""

    project: str = "AML Sentinel"
    status: str = "completed"
    summary: AnalysisSummary
    validation: dict[str, Any]
    rule_alerts: list[Alert]
    graph_alerts: list[Alert]
    account_risks: list[AccountRisk]
