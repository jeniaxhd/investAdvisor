import asyncio
from copy import deepcopy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.assessment import run_assessment
from backend.cost_estimation import COST_PROMPT
from shared.contracts import AnalystResult, CostEstimate, JudgeReview, PreparedContext, Proposal, Recommendation, Report
from shared.prompts import ANALYST_PROMPTS

SAMPLE = json.loads((Path(__file__).resolve().parents[1] / "examples/report.json").read_text())


def estimate(total=150000):
    return {"estimated_cost": total, "low": total * 0.8, "high": total * 1.2,
            "currency": "EUR", "basis": "Conditional cost estimate from the stated scope.",
            "breakdown": [{"label": "Construction", "quantity": 30, "unit": "spaces",
                           "unit_cost": total / 30, "total": total}],
            "assumptions": ["Indicative rate; supplier quotes are needed."],
            "missing_data": [], "source_ids": []}


def test_cost_is_estimated_not_copied_from_user_and_gap_uses_estimate():
    sample = deepcopy(SAMPLE)
    sample["proposal"].update(estimated_cost=1, available_budget=100000)
    calls = []

    async def llm(prompt, payload):
        calls.append((prompt, payload))
        if prompt == COST_PROMPT:
            assert "estimated_cost" not in payload["proposal"]
            assert "available_budget" not in payload["proposal"]
            return json.dumps(estimate())
        role = next(role for role, text in ANALYST_PROMPTS.items() if prompt == text)
        result = next(item for item in sample["results"] if item["role"] == role)
        return json.dumps({**result, "score": 63, "score_reason": "Specific assessed tradeoffs."})

    async def judge(payload):
        assert payload["budget_figures"]["estimated_cost"] == 150000
        assert payload["budget_figures"]["budget_gap"] == 50000
        return JudgeReview.model_validate({**sample["judge_review"], "project_outcome": "INSUFFICIENT_EVIDENCE"})

    async def recommend(payload):
        return Recommendation.model_validate({**sample["recommendation"], "score": 37,
                                             "score_reason": "Funding gap and unresolved site evidence."})

    report = asyncio.run(run_assessment(Proposal.model_validate(sample["proposal"]),
        PreparedContext.model_validate(sample["context"]), call_llm=llm, review_stages=(judge, recommend)))
    assert report.proposal.estimated_cost is None
    assert report.proposal.available_budget == 100000
    assert report.cost_estimate.estimated_cost == 150000
    assert report.budget_figures.budget_gap == 50000
    assert report.recommendation.score == 37
    assert calls[0][0] == COST_PROMPT
    assert len(calls) == 5


@pytest.mark.parametrize("score", [0, 20, 37, 81, 100])
def test_backend_preserves_individual_scores(score):
    recommendation = Recommendation.model_validate({**SAMPLE["recommendation"], "score": score,
                                                   "score_reason": "Evidence-based assessment."})
    assert recommendation.score == score


@pytest.mark.parametrize("score", [-1, 101, 12.5, True, "20"])
def test_backend_rejects_invalid_scores(score):
    with pytest.raises(ValidationError):
        AnalystResult.model_validate({**SAMPLE["results"][0], "score": score})


def test_breakdown_must_match_estimated_total():
    value = estimate()
    value["breakdown"][0]["total"] = 140000
    with pytest.raises(ValidationError):
        CostEstimate.model_validate(value)


def test_unknown_cost_stays_null_when_scope_is_missing():
    value = {**estimate(), "estimated_cost": None, "low": None, "high": None,
             "breakdown": [], "missing_data": ["Number and area of cottages."]}
    assert CostEstimate.model_validate(value).estimated_cost is None


def test_legacy_saved_json_roundtrips_unchanged():
    assert Report.model_validate(SAMPLE).model_dump(mode="json") == SAMPLE


def test_unavailable_analyst_cannot_return_score():
    value = {**SAMPLE["results"][0], "availability": "unavailable", "error": "Unavailable",
             "verdict": "unknown", "key_points": [], "assumptions": [], "source_ids": [],
             "score": 20, "score_reason": "Not evaluated."}
    with pytest.raises(ValidationError):
        AnalystResult.model_validate(value)


def test_score_requires_evidence_reason():
    with pytest.raises(ValidationError):
        Recommendation.model_validate({**SAMPLE["recommendation"], "score": 20})