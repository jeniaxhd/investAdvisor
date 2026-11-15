"""Single-attempt Judge and recommendation functions for issue #11.

Inject #2's call_llm exactly as for the four analysts. #13 owns ordering, bounded
rounds and exception handling. No SDK, fixture loading or network setup lives here.
"""

from collections.abc import Sequence

from pydantic import ValidationError

from shared.contracts import (
    AnalystResult,
    BudgetFigures,
    CostEstimate,
    JudgeReview,
    PreparedContext,
    Proposal,
    Recommendation,
)
from shared.scoring import summarize_scores, outcome_for
from shared.review_prompts import JUDGE_PROMPT, RECOMMENDATION_PROMPT

from .analysts import CallLLM


class JudgeResponseError(ValueError):
    """Judge returned an invalid response; the runner must not imply it passed."""


class RecommendationResponseError(ValueError):
    """Recommendation is malformed or contradicts the agreed approval rule."""


def _payload(
    proposal: Proposal,
    context: PreparedContext,
    budget_figures: BudgetFigures,
    results: Sequence[AnalystResult],
) -> dict:
    if len(results) != 4 or {result.role for result in results} != {
        "demand", "location", "economics", "budget",
    }:
        raise ValueError("Posúdenie vyžaduje práve jeden výsledok každej zo štyroch rolí.")
    for field in ("available_budget", "currency"):
        if getattr(proposal, field) != getattr(budget_figures, field):
            raise ValueError("Rozpočtové údaje nezodpovedajú pôvodnému návrhu.")
    # Fresh plain JSON data for each call; client mutations cannot edit originals.
    return {
        "proposal": proposal.model_dump(mode="json"),
        "context": context.model_dump(mode="json"),
        "budget_figures": budget_figures.model_dump(mode="json"),
        "results": [result.model_dump(mode="json") for result in results],
    }


async def review_analyses(
    proposal: Proposal,
    context: PreparedContext,
    budget_figures: BudgetFigures,
    results: Sequence[AnalystResult],
    *,
    call_llm: CallLLM,
) -> JudgeReview:
    """Review one completed analyst round; never retry or rerun any analyst.

    Provider/configuration errors and cancellation propagate to #13 unchanged.
    On a technical Judge failure, #13 can construct unavailable_judge_review().
    """
    payload = _payload(proposal, context, budget_figures, results)
    response = await call_llm(JUDGE_PROMPT, payload)
    try:
        review = JudgeReview.model_validate_json(response)
    except ValidationError:
        raise JudgeResponseError(
            "Odpoveď Judge nemá platný formát JSON podľa schémy."
        ) from None
    if review.availability != "ok":
        raise JudgeResponseError(
            "Nedostupnosť Judge musí vyhodnotiť backend, nie model."
        )
    if len(review.scores) != 20:
        raise JudgeResponseError("Judge musí ohodnotiť všetkých 20 kritérií.")
    known_sources = {source.id for source in context.sources}
    if any(set(score.source_ids) - known_sources for score in review.scores):
        raise JudgeResponseError("Judge uviedol neznámy zdroj hodnotenia.")
    summary = summarize_scores(review, budget_figures, results)
    return review.model_copy(update={"project_outcome": outcome_for(summary)})


def unavailable_judge_review() -> JudgeReview:
    """Explicit backend placeholder, without echoing provider bodies or secrets."""
    return JudgeReview(
        availability="unavailable",
        error="Kontrola Judge je nedostupná. Posúdenie sa nepodarilo dokončiť.",
        status="INSUFFICIENT_EVIDENCE",
        project_outcome="INSUFFICIENT_EVIDENCE",
        issues=[],
        summary="Výsledky analytikov neboli skontrolované.",
        limitations=["Nedostupná kontrola nie je úspešne dokončené overenie."],
    )


async def make_recommendation(
    proposal: Proposal,
    context: PreparedContext,
    budget_figures: BudgetFigures,
    results: Sequence[AnalystResult],
    judge_review: JudgeReview,
    *,
    call_llm: CallLLM,
    cost_estimate: CostEstimate | None = None,
) -> Recommendation:
    """Recommend from the final Judge review, or fail closed without another call.

    Invalid model output raises RecommendationResponseError. The caller displays
    a readable error or an explicitly labelled saved fallback; no hidden repair.
    """
    payload = _payload(proposal, context, budget_figures, results)
    if judge_review.availability == "unavailable":
        return Recommendation(
            outcome="INSUFFICIENT_EVIDENCE",
            rationale=[
                "Kontrola Judge je nedostupná, preto nemožno podložiť záverečné posúdenie.",
                "Samotné odpovede analytikov nepredstavujú skontrolované odporúčanie.",
            ],
            changes_or_next_steps=["Po obnovení služby skúste nové posúdenie."],
            limitations=[
                "Výsledky neboli skontrolované; nejde o schválenie ani zamietnutie investície.",
            ],
        )
    summary = summarize_scores(judge_review, budget_figures, results)
    expected_outcome = outcome_for(summary)
    payload["scoring"] = summary.model_dump(mode="json")
    payload["judge_review"] = judge_review.model_dump(mode="json")
    if cost_estimate is not None:
        payload["cost_estimate"] = cost_estimate.model_dump(mode="json")
    response = await call_llm(RECOMMENDATION_PROMPT, payload)
    try:
        recommendation = Recommendation.model_validate_json(response)
    except ValidationError:
        raise RecommendationResponseError(
            "Odporúčanie nemá platný formát JSON podľa schémy."
        ) from None
    if not 2 <= len(recommendation.rationale) <= 4 or len(
        recommendation.changes_or_next_steps
    ) > 3 or not recommendation.limitations:
        raise RecommendationResponseError(
            "Odporúčanie musí uviesť 2 až 4 dôvody, najviac 3 ďalšie kroky a obmedzenia."
        )
    for item in recommendation.improvements:
        if set(item.source_ids) - {source.id for source in context.sources}:
            raise RecommendationResponseError("Unknown improvement source")
        if item.cost_line_index is not None and (cost_estimate is None or item.cost_line_index >= len(cost_estimate.breakdown)):
            raise RecommendationResponseError("Unknown improvement cost line")
    if recommendation.outcome != expected_outcome:
        raise RecommendationResponseError(
            "Odporúčanie odporuje vypočítanému skóre alebo kritickým prekážkam Judge."
        )
    return recommendation
