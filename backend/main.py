"""FastAPI application entry point for AML Sentinel (Person 4).

Run locally from the project root with:
    uvicorn backend.main:app --reload
"""

from fastapi import FastAPI

from backend.api.routes import DISCLAIMER, router

app = FastAPI(
    title="AML Sentinel API",
    version="0.1.0",
    description=(
        "Backend-only hackathon prototype for synthetic financial transaction "
        f"monitoring.\n\n**Disclaimer:** {DISCLAIMER}"
    ),
)

app.include_router(router)
