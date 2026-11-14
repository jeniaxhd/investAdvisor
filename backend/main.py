"""Minimal local backend. Assessment/workflow integration belongs to Issue #13."""

from fastapi import FastAPI

app = FastAPI(title="InvestAdvisor demo")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
