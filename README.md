# AML Sentinel (Backend Prototype)

Backend-only hackathon prototype for synthetic financial transaction monitoring. It accepts synthetic transaction CSV uploads, validates rows, runs rule-based and graph-based pattern checks, calculates account-level risk scores, and returns a combined JSON report via FastAPI.

> **Disclaimer:** This prototype uses **synthetic/demo transaction data** and **demonstration thresholds and risk weights** (not official regulatory standards). Risk scores only prioritize patterns for review; they do **not** prove money laundering or make enforcement decisions.

## Technology Stack

- Python 3.13
- Pandas
- NumPy
- NetworkX
- FastAPI
- Uvicorn
- Pydantic
- pytest (with FastAPI `TestClient` / `httpx`)

## Team Contributions & Fixed Interfaces

| Team Member | Module Path | Fixed Public Function | Status |
|---|---|---|---|
| Person 1 | `backend/ingestion/` (`validator.py`) | `load_and_validate_csv(file_path) -> (clean_df, validation_report)` | Baseline MVP included (replaceable) |
| Person 2 | `backend/detection/` (`rules.py`) | `run_rule_checks(transactions) -> list[dict]` | Baseline MVP included (replaceable) |
| Person 3 | `backend/graph_analysis/` (`analyzer.py`) | `run_graph_checks(transactions) -> list[dict]` | Baseline MVP included (replaceable) |
| Person 4 | `backend/scoring/`, `backend/api/`, `backend/main.py` | `calculate_risk(rule_alerts, graph_alerts) -> list[dict]` + FastAPI | Complete |

Fixed CSV columns (do not rename):
`transaction_id`, `sender_id`, `receiver_id`, `amount`, `timestamp`, `transaction_type`, `currency`, `status`

> When teammates deliver their final modules, drop them into `backend/ingestion/`, `backend/detection/`, and `backend/graph_analysis/` keeping each fixed public function exported from its package `__init__.py`.

## Folder Structure

```text
backend/
    __init__.py
    main.py
    ingestion/
        __init__.py
        validator.py        # Person 1 interface (baseline MVP)
    detection/
        __init__.py
        rules.py            # Person 2 interface (baseline MVP)
    graph_analysis/
        __init__.py
        analyzer.py         # Person 3 interface (baseline MVP)
    scoring/
        __init__.py
        risk_engine.py      # Person 4 (Day 1)
    api/
        __init__.py
        schemas.py          # Person 4 (Day 2)
        routes.py           # Person 4 (Day 2)
tests/
    test_risk_engine.py
    test_pipeline_modules.py
    test_api.py
data/
    synthetic_transactions.csv
requirements.txt
README.md
```

## Installation & Virtual Environment Setup (Windows PowerShell)

```powershell
# 1. Create a Python 3.13 virtual environment
py -3.13 -m venv .venv

# 2. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
python -m pip install -r requirements.txt
```

## Run the Backend

```powershell
python -m uvicorn backend.main:app --reload
```

Open:
- Health check: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`

To test via Swagger: open `/docs`, expand `POST /analyze`, click **Try it out**, choose `data/synthetic_transactions.csv`, and click **Execute**.

## API Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Health check returning `{"status": "AML Sentinel backend running"}` |
| `POST` | `/analyze` | Accepts a `.csv` file upload (`file`), executes all 4 modules in order, returns combined JSON |
| `GET` | `/docs` | Interactive OpenAPI / Swagger documentation |

## Example CSV Input (`data/synthetic_transactions.csv`)

```csv
transaction_id,sender_id,receiver_id,amount,timestamp,transaction_type,currency,status
TXN-001,ACC-101,ACC-102,9500.00,2026-12-01T10:00:00Z,TRANSFER,USD,COMPLETED
TXN-002,ACC-101,ACC-102,9600.00,2026-12-01T10:15:00Z,TRANSFER,USD,COMPLETED
TXN-003,ACC-102,ACC-103,19000.00,2026-12-01T11:00:00Z,WIRE,USD,COMPLETED
TXN-004,ACC-103,ACC-101,18900.00,2026-12-01T12:00:00Z,WIRE,USD,COMPLETED
TXN-005,ACC-200,ACC-201,250.00,2026-12-01T13:30:00Z,PAYMENT,USD,COMPLETED
```

## Example JSON Response Structure

```json
{
  "project": "AML Sentinel",
  "status": "completed",
  "summary": {
    "total_transactions": 5,
    "valid_transactions": 5,
    "rejected_transactions": 0,
    "total_alerts": 6
  },
  "validation": {},
  "rule_alerts": [],
  "graph_alerts": [],
  "account_risks": [
    {
      "account_id": "ACC-101",
      "risk_score": 100,
      "risk_level": "CRITICAL",
      "alert_count": 5,
      "alert_ids": ["RULE-0001", "RULE-0002", "RULE-0004", "RULE-0005", "GRAPH-0001"],
      "reasons": ["..."]
    }
  ]
}
```

## Risk Scoring Engine (Person 4 — Day 1)

Defined in `backend/scoring/risk_engine.py` (exported from `backend/scoring`).

- **Severity points (configurable demo weights in `DEFAULT_SEVERITY_WEIGHTS`):** `LOW = 10`, `MEDIUM = 20`, `HIGH = 35`, `CRITICAL = 50`
- **Maximum account score (`DEFAULT_MAX_SCORE`):** `100`
- **Risk levels (configurable demo thresholds in `DEFAULT_RISK_LEVEL_THRESHOLDS`):** `0–29 = LOW`, `30–59 = MEDIUM`, `60–79 = HIGH`, `80–100 = CRITICAL`
- **Duplicate prevention:** Tracks `seen_alert_ids` per account so the same `alert_id` is counted at most once per account.
- **Invalid inputs:** Malformed or empty alert dicts raise `ValueError`.
- **Call signature:**
  ```python
  from backend.scoring import calculate_risk
  account_risks = calculate_risk(rule_alerts, graph_alerts)
  ```

## Run Tests

```powershell
# All tests (concise)
python -m pytest -q

# Risk scoring unit tests only
python -m pytest tests/test_risk_engine.py -v

# API integration tests only
python -m pytest tests/test_api.py -v
```

## Project Limitations

- Uses synthetic/demo CSV data only (no database, authentication, or real banking integrations).
- Severity weights, risk-level thresholds, rule thresholds, and graph thresholds are prototype demonstration values—not regulatory standards.
- Baseline MVP modules for Persons 1–3 are included so the pipeline runs end-to-end; swap them when teammates finalize theirs.
- Uploaded CSVs are processed via temporary files deleted immediately after analysis.
- Does not prove money laundering or make enforcement decisions.
