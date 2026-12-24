# AML Detection Backend

A small Python backend that validates transaction CSV files, runs explainable
rule-based checks, and analyzes transaction networks. Alerts are indicators for
human review, not evidence of criminal activity.

## Project layout

```text
backend/
  detection/       Rule-based transaction checks
  graph_analysis/  Transaction graph construction and graph checks
  ingestion/       CSV loading, validation, and normalization
  main.py          Pipeline orchestration and command-line entry point
data/
  sample_transactions.csv
tests/             Ingestion, rule, graph, and integration tests
requirements.txt
```

## Setup

From the project root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run the backend

Run the sample dataset from the project root:

```powershell
python -m backend.main
```

Provide a different CSV as the optional positional argument:

```powershell
python -m backend.main path\to\transactions.csv
```

The command prints JSON containing the validation report, loaded row count,
rule alerts, graph alerts, and a combined alert list. File-level input errors
are included in the report and cause a nonzero process exit; invalid individual
rows are reported and excluded while processing continues.

The Python API is also available:

```python
from backend.main import run_backend_pipeline

result = run_backend_pipeline("data/sample_transactions.csv")
```

## Pipeline and detection behavior

1. Ingestion validates CSV rows and returns a normalized DataFrame with the
   fixed eight-column transaction schema.
2. Rule checks detect rapid fund movement, high transaction frequency,
   structuring indicators, and dormant-to-active activity.
3. Graph checks find time-ordered circular flows and repeated pass-through
   behavior, returning alert dictionaries compatible with rule alerts.

The demonstration rule settings match the planted sample patterns: frequency
uses a 60-minute window, and structuring uses a 50,000 demonstration amount
threshold with a 12-hour window. These are example heuristics, not legal
thresholds.

## Tests

Run all unit and integration tests from the project root:

```powershell
python -m pytest -q
```

The sample CSV contains 50 rows: 46 valid transactions and 4 rejected rows.
The integration test verifies ingestion plus all four rule patterns and both
graph patterns against that data.
