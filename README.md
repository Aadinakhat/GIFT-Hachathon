# AML Sentinel — Transaction Monitoring Prototype

A full-stack **Anti-Money Laundering (AML) transaction-monitoring prototype** built for the **GIFT IFIH Hackathon**. It ingests transaction CSV files, validates and normalizes records, runs explainable rule-based and graph-based detection checks, calculates per-account risk scores, exposes results via FastAPI, and presents them in a React + Vite investigation dashboard.

> **Disclaimer:** This is a hackathon decision-support prototype using **synthetic demo data** and **configurable demonstration thresholds/weights** (not regulatory standards). Alerts indicate patterns for **human review** — they do not prove money laundering or make automated enforcement decisions.

---

## Architecture & Pipeline

```text
CSV Upload (React UI or POST /analyze)
        │
        ▼
1. Person 1 — Ingestion & Validation  (load_and_validate_csv)
        │   clean_df (8 fixed columns) + validation_report
        ├──────────────────────────────┐
        ▼                              ▼
2. Person 2 — Rule Engine      3. Person 3 — Graph Engine
   (run_rule_checks)              (run_graph_checks)
        │                              │
        └──────────────┬───────────────┘
                       ▼
4. Person 4 — Risk Scoring  (calculate_risk)
        │
        ▼
Combined JSON Response (FastAPI) ──► React + Vite Frontend
```

---

## Project Structure

```text
.
├── backend/
│   ├── __init__.py
│   ├── main.py                     # FastAPI app, pipeline runner, and CLI entry point
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py               # GET /, POST /analyze, JSON safety helpers
│   │   └── schemas.py              # Pydantic response schemas
│   ├── ingestion/                  # Person 1: CSV reading, schema, validation, cleaning
│   │   ├── __init__.py
│   │   ├── README.md
│   │   ├── cleaner.py
│   │   ├── csv_reader.py
│   │   ├── schema.py
│   │   └── validator.py
│   ├── detection/                  # Person 2: Rule-based transaction checks
│   │   ├── __init__.py
│   │   ├── rule_engine.py
│   │   └── rules.py
│   ├── graph_analysis/             # Person 3: NetworkX graph builder & pattern checks
│   │   ├── __init__.py
│   │   ├── graph_builder.py
│   │   └── graph_detector.py
│   └── scoring/                    # Person 4: Account risk scoring engine
│       ├── __init__.py
│       └── risk_engine.py
├── frontend/                       # React + Vite dashboard (proxied to FastAPI)
│   ├── public/
│   │   └── sample_transactions.csv
│   ├── src/
│   │   ├── components/
│   │   │   ├── AccountDossierContent.jsx
│   │   │   ├── ContourMap.jsx
│   │   │   ├── CornerMarks.jsx
│   │   │   ├── DataQualitySection.jsx
│   │   │   ├── Header.jsx
│   │   │   ├── Hero.jsx
│   │   │   ├── NetworkSection.jsx
│   │   │   ├── OverviewSection.jsx
│   │   │   ├── RiskAccountsSection.jsx
│   │   │   ├── RiskBadge.jsx
│   │   │   └── UploadSection.jsx
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── README.md
│   └── vite.config.js
├── data/
│   └── sample_transactions.csv     # 50 synthetic rows (46 valid, 4 invalid)
├── tests/
│   ├── test_api.py
│   ├── test_graph_analysis.py
│   ├── test_ingestion.py
│   ├── test_pipeline.py
│   ├── test_risk_engine.py
│   └── test_rules.py
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup & Run (Windows PowerShell)

### 1. Start the Backend API (Terminal 1)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

- Health check: `http://127.0.0.1:8000/`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

*(If PowerShell blocks venv activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal first.)*

### 2. Start the Frontend UI (Terminal 2)

Requires **Node.js** (tested on v24).

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

*(Uses `npm.cmd` so PowerShell script execution policies don't block `npm.ps1`.)*

- Open **`http://127.0.0.1:5173/`**
- Click **Start analysis** → **Try sample data** (or drag and drop your own CSV)

### Optional: Run Backend as a CLI

```powershell
python -m backend.main
python -m backend.main path\to\transactions.csv
```

---

## API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Health check (`{"status": "AML Sentinel backend running"}`) |
| `POST` | `/analyze` | Upload a `.csv` file (`multipart/form-data`, field `file`) and receive validation, rule alerts, graph alerts, and account risk scores |
| `GET` | `/docs` | Automatic OpenAPI / Swagger UI documentation |

### Required CSV Schema

All 8 columns are required in uploaded CSVs:

| Column | Example | Rule |
| --- | --- | --- |
| `transaction_id` | `TXN_001` | Unique, non-blank text |
| `sender_id` | `ACC_001` | Non-blank text |
| `receiver_id` | `ACC_002` | Non-blank text |
| `amount` | `25000.00` | Finite number `> 0` |
| `timestamp` | `2026-10-05 10:00:00` | `YYYY-MM-DD HH:MM:SS` (ISO `T` accepted, no timezone) |
| `transaction_type` | `NEFT` | Stored uppercase (e.g., `UPI`, `NEFT`, `RTGS`, `IMPS`, `WIRE`) |
| `currency` | `INR` | 3-letter ISO-style code, stored uppercase |
| `status` | `SUCCESS` | `SUCCESS`, `FAILED`, or `PENDING` |

### Example `POST /analyze` Response Shape

```json
{
  "project": "AML Sentinel",
  "status": "completed",
  "summary": {
    "total_transactions": 50,
    "valid_transactions": 46,
    "rejected_transactions": 4,
    "total_alerts": 9
  },
  "validation": {
    "total_rows": 50,
    "valid_rows": 46,
    "rejected_rows": 4,
    "rejected_records": [
      {
        "row_number": 47,
        "transaction_id": "TXN_047",
        "reason": "amount must be greater than 0"
      }
    ],
    "errors": []
  },
  "rule_alerts": [],
  "graph_alerts": [],
  "account_risks": [
    {
      "account_id": "ACC_MID_01",
      "risk_score": 100,
      "risk_level": "CRITICAL",
      "alert_count": 4,
      "alert_ids": ["RULE-0001", "RULE-0002", "RULE-0003", "GRAPH-8c8a6c76fb26"],
      "reasons": ["..."]
    }
  ]
}
```

---

## Detection Rules & Demo Scoring

### Rule-based checks (`backend/detection/rules.py`)
- **`RAPID_FUND_MOVEMENT`** (`HIGH`) — Incoming transfer followed by ≥ 80% outgoing within 30 minutes (fires once per qualifying incoming transfer).
- **`HIGH_TRANSACTION_FREQUENCY`** (`MEDIUM`) — ≥ 5 outgoing transfers within 60 minutes.
- **`STRUCTURING_INDICATOR`** (`HIGH`) — ≥ 3 transfers between `40,000` and `49,999.99` (below a `50,000` demo threshold) within 12 hours.
- **`DORMANT_TO_ACTIVE`** (`HIGH`) — Activity gap ≥ 30 days followed by ≥ 3 transfers within 60 minutes.

### Graph-based checks (`backend/graph_analysis/graph_detector.py`)
- **`circular_flow`** (`HIGH`) — Time-ordered directed loops of length 3–4 within 72 hours (same currency, `SUCCESS` only, excluding self-transfers).
- **`pass_through`** (`MEDIUM`) — Accounts receiving ≥ `10,000` and forwarding 80%–105% within 24 hours on ≥ 2 occasions (same currency, excluding refunds/self-transfers).

### Risk scoring (`backend/scoring/risk_engine.py`)
- Demo severity weights: `LOW = 10`, `MEDIUM = 20`, `HIGH = 35`, `CRITICAL = 50` (capped at `100`).
- Risk level bands: `80–100 CRITICAL`, `60–79 HIGH`, `30–59 MEDIUM`, `0–29 LOW`.
- Deduplicates alert IDs per account so the same alert is never counted twice for the same account.

---

## Sample Dataset (`data/sample_transactions.csv`)

Contains **50 synthetic rows** (**46 valid**, **4 invalid**) covering all four rule patterns, both graph patterns, ordinary activity, and explicit validation failures:
- Row `47` (`TXN_047`): negative amount
- Row `48` (`TXN_048`): invalid timestamp format
- Row `49` (`TXN_031`): duplicate `transaction_id`
- Row `50` (`TXN_050`): unsupported status (`CANCELLED`)

---

## Frontend Highlights (`frontend/`)

- **Hero & Upload (`01`):** Drag-and-drop CSV upload, **Try sample data** button, loading/error states, and live backend health indicator. Sections `02`–`05` remain locked until a valid analysis succeeds, and a failed or new upload clears old results.
- **Overview (`02`):** KPI grid (`total`, `valid`, `rejected`, `alerts`), risk-level bar chart, and clickable alert rows.
- **Risk Accounts (`03`):** Searchable, filterable table sorted by score with a floating Account Dossier panel.
- **Network (`04`):** Dark interactive SVG graph drawn solely from `graph_alerts` with risk-coloured pill nodes, direction arrows, legend, zoom/pan/reset controls, pattern highlighting, and inline node dossier panel that keeps the graph unobstructed.
- **Data Quality (`05`):** Displays validation counts and rejected rows with row number, transaction ID, and reason.

---

## Testing & Verification

Run the full backend test suite:

```powershell
python -m pytest -q
```

Build the frontend for production:

```powershell
cd frontend
npm.cmd run build
```

---

## Team Contributions

| Person | Module | Key Files |
| --- | --- | --- |
| **Person 1** | Data Ingestion & Validation | `backend/ingestion/*`, `data/sample_transactions.csv`, `tests/test_ingestion.py` |
| **Person 2** | Rule-Based Detection | `backend/detection/*`, `tests/test_rules.py` |
| **Person 3** | Graph Analysis & Integration | `backend/graph_analysis/*`, `tests/test_graph_analysis.py`, `tests/test_pipeline.py` |
| **Person 4** | Risk Scoring & FastAPI | `backend/scoring/*`, `backend/api/*`, `backend/main.py`, `tests/test_risk_engine.py`, `tests/test_api.py` |
| **Frontend** | React + Vite Dashboard | `frontend/*` |

---

## Known Limitations

- Thresholds, time windows, and severity weights are demonstration values for synthetic data — not regulatory limits or production calibration.
- The network visualization displays transactions included in `graph_alerts` only (non-alerted background transactions are not returned by `POST /analyze`).
- `rule_alerts` numbering (`RULE-0001`, `RULE-0002`, ...) can shift across Python process restarts because `rules.py` iterates over Python `set()` objects; scores, accounts, and evidence remain identical.
