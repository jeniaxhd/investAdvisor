"""Four independent, single-attempt analyst calls for issue #6.

Pass #2's async Claude call_llm wrapper; #13 owns concurrency and retries.
This module never loads fixtures, creates SDK clients or registers tools.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import ValidationError

from shared.contracts import (
    AnalystResult,
    BudgetFigures,
    JudgeReview,
    PreparedContext,
    Proposal,
    Role,
    validate_source_ids,
)
from shared.prompts import ANALYST_PROMPTS

CallLLM = Callable[[str, dict[str, Any]], Awaitable[str]]


class AnalystResponseError(ValueError):
    """Invalid model output; #13 may retry this analyst once."""


async def _analyze(
    role: Role,
    proposal: Proposal,
    context: PreparedContext,
    budget_figures: BudgetFigures,
    *,
    call_llm: CallLLM,
    judge_feedback: JudgeReview | None,
) -> AnalystResult:
    for field in ("estimated_cost", "available_budget", "currency"):
        if getattr(proposal, field) != getattr(budget_figures, field):
            # Bad application input is not a failed model attempt.
            raise ValueError("Rozpočtové údaje nezodpovedajú pôvodnému návrhu.")

    # Serialize afresh per invocation, preserving originals across siblings/repeats.
    payload = {
        "proposal": proposal.model_dump(mode="json"),
        "context": context.model_dump(mode="json"),
        "budget_figures": budget_figures.model_dump(mode="json"),
        "judge_feedback": (
            judge_feedback.model_dump(mode="json") if judge_feedback is not None else None
        ),
    }
    response = await call_llm(ANALYST_PROMPTS[role], payload)
    try:
        result = AnalystResult.model_validate_json(response)
    except ValidationError as exc:
        raise AnalystResponseError(
            "Odpoveď analytika nemá platný formát JSON podľa schémy."
        ) from exc
    if result.role != role:
        raise AnalystResponseError("Odpoveď analytika má inú rolu, než bola požadovaná.")
    if result.availability != "ok":
        raise AnalystResponseError(
            "Nedostupnosť analytika musí vyhodnotiť backend, nie model."
        )
    try:
        validate_source_ids(result, context)
    except ValueError as exc:
        raise AnalystResponseError(
            "Odpoveď analytika odkazuje na neznámy zdroj."
        ) from exc
    return result


async def analyze_demand(
    proposal: Proposal,
    context: PreparedContext,
    budget_figures: BudgetFigures,
    *,
    call_llm: CallLLM,
    judge_feedback: JudgeReview | None = None,
) -> AnalystResult:
    """Assess supplied visitor need and seasonality without inventing observations."""
    return await _analyze(
        "demand", proposal, context, budget_figures,
        call_llm=call_llm, judge_feedback=judge_feedback,
    )


async def analyze_location(
    proposal: Proposal,
    context: PreparedContext,
    budget_figures: BudgetFigures,
    *,
    call_llm: CallLLM,
    judge_feedback: JudgeReview | None = None,
) -> AnalystResult:
    """Assess supplied access/constraints without GIS or assumed legal clearance."""
    return await _analyze(
        "location", proposal, context, budget_figures,
        call_llm=call_llm, judge_feedback=judge_feedback,
    )


async def analyze_economics(
    proposal: Proposal,
    context: PreparedContext,
    budget_figures: BudgetFigures,
    *,
    call_llm: CallLLM,
    judge_feedback: JudgeReview | None = None,
) -> AnalystResult:
    """Discuss supplied costs and assumptions without invented exact returns/ROI."""
    return await _analyze(
        "economics", proposal, context, budget_figures,
        call_llm=call_llm, judge_feedback=judge_feedback,
    )


async def analyze_budget(
    proposal: Proposal,
    context: PreparedContext,
    budget_figures: BudgetFigures,
    *,
    call_llm: CallLLM,
    judge_feedback: JudgeReview | None = None,
) -> AnalystResult:
    """Explain supplied figures and funding conditions without grant discovery."""
    return await _analyze(
        "budget", proposal, context, budget_figures,
        call_llm=call_llm, judge_feedback=judge_feedback,
    )


# Stable role order for #13; no calls, scheduling or retries happen at import time.
ANALYSTS = {
    "demand": analyze_demand,
    "location": analyze_location,
    "economics": analyze_economics,
    "budget": analyze_budget,
}
