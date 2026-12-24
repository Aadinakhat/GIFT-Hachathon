# AML Sentinel — Data Ingestion & Validation Module

Owner: **Person 1** (Ingestion & Validation only).  
No rule checks, graph checks, risk scoring, or API endpoints live here.

## Public Interface

```python
from backend.ingestion.csv_reader import load_and_validate_csv

clean_df, validation_report = load_and_validate_csv("data/sample_transactions.csv")
```

Person 2 (`run_rule_checks`) and Person 3 (`run_graph_checks`) receive `clean_df` (a `pandas.DataFrame`) with the exact 8 columns and dtypes below.

### Output: `clean_df` (`pandas.DataFrame`)

Exactly 8 columns in this fixed order, index reset (`0..N-1`):

| Column | Dtype | Notes |
| --- | --- | --- |
| `transaction_id` | `string` | Preserves original case; unique across valid rows |
| `sender_id` | `string` | Preserves original case |
| `receiver_id` | `string` | Preserves original case |
| `amount` | `float64` | Finite, strictly `> 0` |
| `timestamp` | `datetime64` (`datetime64[us]` on pandas 3.x, `datetime64[ns]` on pandas 2.x) | Parsed from `YYYY-MM-DD HH:MM:SS` (ISO `T` accepted), no timezone |
| `transaction_type` | `string` | Stored uppercase |
| `currency` | `string` | 3-letter code, stored uppercase |
| `status` | `string` | `SUCCESS`, `FAILED`, or `PENDING` (stored uppercase) |

### Output: `validation_report` (`dict`, JSON-serializable)

```json
{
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
}
```

- `row_number` is 1-based over data rows (excluding the header).
- Multiple problems on the same row are joined with `; ` in `reason`.
- File-level issues (missing, empty, unreadable, duplicate/missing columns) never raise; they return an empty 8-column DataFrame with a message in `errors` and no full file paths or stack traces.

## Sample Dataset (`data/sample_transactions.csv`)

Contains **50 synthetic rows**: **46 valid** and **4 invalid**.

### Invalid Rows (4)

| Row # | `transaction_id` | Issue |
| --- | --- | --- |
| 47 | `TXN_047` | Negative amount (`-500.00`) |
| 48 | `TXN_048` | Bad timestamp (`2026/10/21 12:00:00`) |
| 49 | `TXN_031` | Duplicate `transaction_id` |
| 50 | `TXN_050` | Unsupported status (`CANCELLED`) |

### Planted AML Test Patterns (Separate Accounts)

| # | Pattern | Key Account ID(s) | Rows / Details |
| --- | --- | --- | --- |
| 1 | Rapid movement | `ACC_RAPID_01` (from `ACC_SRC_RAPID` to `ACC_DST_RAPID`) | `TXN_001`–`TXN_002`: receives `90000`, sends `85000` 12 minutes later (`2026-10-05 10:00` → `10:12`) |
| 2 | High frequency | `ACC_FREQ_01` (to `ACC_FREQ_DST_01`..`ACC_FREQ_DST_10`) | `TXN_003`–`TXN_012`: 10 transfers within 1 hour (`2026-10-06 11:00`–`11:54`) |
| 3 | Structuring | `ACC_STRUCT_01` (to `ACC_STRUCT_DST_01`) | `TXN_013`–`TXN_017`: 5 transfers between `48000` and `49999` on `2026-10-07` (demo threshold `50000`, not a legal limit) |
| 4 | Dormant-to-active | `ACC_DORM_01` (to `ACC_DORM_OLD_DST`, `ACC_DORM_DST_01`..`03`) | `TXN_018`–`TXN_021`: 1 transfer on `2026-06-01`, 129-day gap, then 3-transfer burst on `2026-10-08` |
| 5 | Cycle (`A → B → C → A`) | `ACC_CYC_A`, `ACC_CYC_B`, `ACC_CYC_C` | `TXN_022`–`TXN_024`: circular transfers on `2026-10-09` (`25000` → `24800` → `24500`) |
| 6 | Intermediary | `ACC_MID_01` (in: `ACC_MID_IN_01`..`03`; out: `ACC_MID_OUT_01`..`03`) | `TXN_025`–`TXN_030`: receives from 3 accounts and forwards to 3 accounts within 35 minutes on `2026-10-10` |

### Ordinary Activity (16 valid rows)

Rows `TXN_031`–`TXN_046` use `ACC_ORD_*` accounts, including a `FAILED` record (`TXN_042`), a `PENDING` record (`TXN_043`), a self-transfer (`TXN_044`), a lowercase row normalized on load (`TXN_045`), and an ISO `T` timestamp (`TXN_046`).

## Setup & Tests

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pandas pytest
python -m pytest tests/test_ingestion.py -q
```
