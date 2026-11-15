"""Local assessment API with explicit saved-demo fallback."""

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import Response

from backend.assessment import (
    AssessmentError, ReviewStages, load_context, load_saved_report, run_assessment,
)
from backend.llm_client import call_llm
from investadvisor.analysts import CallLLM
from investadvisor.review import make_recommendation, review_analyses
from shared.contracts import CostEstimate, AnalystResult, BudgetFigures, JudgeReview, PreparedContext, Proposal, Report

from backend.opportunities import CandidateId, OpportunityRequest, OpportunityReport, recommend_opportunities

app = FastAPI(title="Invest Advisor")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def get_llm_client() -> CallLLM:
    return call_llm


def get_review_stages(llm: Annotated[CallLLM, Depends(get_llm_client)]) -> ReviewStages:
    def inputs(payload):
        return (
            Proposal.model_validate(payload["proposal"]),
            PreparedContext.model_validate(payload["context"]),
            BudgetFigures.model_validate(payload["budget_figures"]),
            [AnalystResult.model_validate(result) for result in payload["results"]],
        )

    async def judge(payload):
        return await review_analyses(*inputs(payload), call_llm=llm)

    async def recommend(payload):
        return await make_recommendation(
            *inputs(payload), JudgeReview.model_validate(payload["judge_review"]), call_llm=llm,
            cost_estimate=CostEstimate.model_validate(payload["cost_estimate"]) if payload.get("cost_estimate") else None,
        )

    return judge, recommend


@app.post("/assess", response_model=Report)
async def assess(
    proposal: Proposal,
    review_stages: Annotated[ReviewStages, Depends(get_review_stages)],
    llm: Annotated[CallLLM, Depends(get_llm_client)],
    mode: Literal["live", "saved_demo"] = "live",
) -> Report:
    try:
        if mode == "saved_demo":
            return load_saved_report(proposal)
        return await run_assessment(proposal, load_context(proposal), call_llm=llm, review_stages=review_stages)
    except AssessmentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from None


@app.post("/recommend", response_model=OpportunityReport)
async def recommend(
    request: OpportunityRequest,
    llm: Annotated[CallLLM, Depends(get_llm_client)],
) -> OpportunityReport:
    try:
        return await recommend_opportunities(request,call_llm=llm)
    except AssessmentError as exc:
        raise HTTPException(status_code=exc.status_code,detail=str(exc)) from None


@app.post("/reports/{candidate_id}.pdf", response_class=Response)
def export_candidate_pdf(candidate_id: CandidateId, report: OpportunityReport) -> Response:
    """Export the validated snapshot in a worker thread, without model calls."""
    from backend.pdf_reports import render_candidate_pdf, pdf_filename

    return Response(
        render_candidate_pdf(report, candidate_id),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{pdf_filename(candidate_id)}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
