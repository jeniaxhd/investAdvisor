"""Local assessment API. Live review integration awaits Issue #11."""

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException

from backend.assessment import (
    AssessmentError, ReviewStages, load_context, load_saved_report, run_assessment,
)
from backend.llm_client import call_llm
from investadvisor.analysts import CallLLM
from shared.contracts import Proposal, Report

app = FastAPI(title="InvestAdvisor demo")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def get_review_stages() -> ReviewStages | None:
    # #11 has no production implementation in main yet. Do not guess imports,
    # prompts or function signatures, or substitute saved/fake model results.
    return None


def get_llm_client() -> CallLLM:
    return call_llm


@app.post("/assess", response_model=Report)
async def assess(
    proposal: Proposal,
    review_stages: Annotated[ReviewStages | None, Depends(get_review_stages)],
    llm: Annotated[CallLLM, Depends(get_llm_client)],
    mode: Literal["live", "saved_demo"] = "live",
) -> Report:
    try:
        if mode == "saved_demo":
            return load_saved_report(proposal)
        if review_stages is None:
            raise AssessmentError(
                "Živé posúdenie zatiaľ nie je zapojené: chýba Judge a odporúčanie z úlohy #11. "
                "Použite uložené demo.",
                503,
            )
        return await run_assessment(proposal, load_context(), call_llm=llm, review_stages=review_stages)
    except AssessmentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from None
