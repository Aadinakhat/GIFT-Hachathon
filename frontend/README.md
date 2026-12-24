# AML Sentinel — Frontend

React + Vite interface for the AML Sentinel FastAPI backend.

- Calls the real backend through Vite's dev proxy (`/api` → `http://127.0.0.1:8000`).
- Zero hard-coded results: every metric, alert, graph edge, and rejected row comes from `POST /analyze`.
- Sample CSV for the **Try sample data** button lives in `public/sample_transactions.csv`.

## Run both backend and frontend (Windows PowerShell)

### Terminal 1 — Start the FastAPI backend

From the project root (`GIFT-Hachathon-Integration`):

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload
```

Backend health check: `http://127.0.0.1:8000/`  
Swagger UI: `http://127.0.0.1:8000/docs`

### Terminal 2 — Start the React frontend

From the project root (`GIFT-Hachathon-Integration`):

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

*(Uses `npm.cmd` so it works even if PowerShell blocks `npm.ps1` scripts. If scripts are allowed on your machine, plain `npm` works too.)*

Open `http://127.0.0.1:5173/` and click **Try sample data** (or drag and drop your own CSV).

## Production build

```powershell
cd frontend
npm.cmd run build
```

Built files are output to `frontend/dist/`.
