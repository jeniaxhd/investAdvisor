"""Four parallel analysts, one scored Judge and one final explanation."""

import asyncio
from collections.abc import Awaitable, Callable
from decimal import Decimal
import os
import unicodedata
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from backend.llm_client import LLMConfigurationError
from backend.cost_estimation import estimate_cost
from backend.budget_analysis import calculate_budget_analysis
from investadvisor.analysts import ANALYSTS, CallLLM
from investadvisor.review import unavailable_judge_review
from shared.scoring import summarize_scores, outcome_for
from shared.contracts import (
    AnalystResult, BudgetFigures, JudgeReview, PreparedContext, Proposal,
    Recommendation, Report, validate_source_ids,
)

ROOT = Path(__file__).resolve().parents[1]

# Small stage adapters keep provider injection shared by all six calls.
JudgeCall = Callable[[dict[str, Any]], Awaitable[JudgeReview]]
RecommendationCall = Callable[[dict[str, Any]], Awaitable[Recommendation]]
ReviewStages = tuple[JudgeCall, RecommendationCall]


class AssessmentError(RuntimeError):
    def __init__(self, detail: str, status_code: int = 502):
        super().__init__(detail)
        self.status_code = status_code


def calculate_budget(proposal: Proposal) -> BudgetFigures:
    gap = None
    if proposal.estimated_cost is not None and proposal.available_budget is not None:
        gap = float(max(
            Decimal(0),
            Decimal(str(proposal.estimated_cost)) - Decimal(str(proposal.available_budget)),
        ))
    try:
        return BudgetFigures(
            estimated_cost=proposal.estimated_cost,
            available_budget=proposal.available_budget,
            budget_gap=gap,
            currency=proposal.currency,
        )
    except ValidationError:
        raise AssessmentError("Rozpočtový rozdiel nemožno presne vyjadriť v spoločnom číselnom formáte.", 422) from None


def _local_path(variable: str, default: str) -> Path:
    path = Path(os.getenv(variable) or default)
    return path if path.is_absolute() else ROOT / path


def load_context(proposal: Proposal | None = None) -> PreparedContext:
    try:
        # A fixed, manually prepared pack; no retrieval, model tools or GIS.
        location = unicodedata.normalize("NFKD", proposal.location if proposal else "")
        location = "".join(c for c in location if not unicodedata.combining(c)).lower()
        default = "data/cottage-context.json" if "nova sedlica" in location else "data/poloniny-context.json"
        text = _local_path("ASSESS_CONTEXT_PATH", default).read_text(encoding="utf-8")
        return PreparedContext.model_validate_json(text)
    except (OSError, UnicodeError, ValueError):
        raise AssessmentError("Pripravený kontext chýba alebo má neplatný formát.", 503) from None


def load_saved_report(proposal: Proposal) -> Report:
    try:
        text = _local_path("ASSESS_SAVED_REPORT_PATH", "examples/report.json").read_text(encoding="utf-8")
        report = Report.model_validate_json(text)
    except (OSError, UnicodeError, ValueError):
        raise AssessmentError("Uložené demo chýba alebo má neplatný formát.", 503) from None
    if proposal != report.proposal:
        raise AssessmentError(
            "Uložené demo patrí k inému návrhu. Obnovte uložené vstupy alebo použite živé posúdenie.",
            409,
        )
    # A loaded snapshot is always a saved example, even if originally captured live.
    return report.model_copy(update={"mode": "saved_demo"})


def _unavailable_analyst(role: str) -> AnalystResult:
    return AnalystResult(
        role=role, availability="unavailable", error="Analytik nevrátil platnú odpoveď ani po jednom opakovaní.",
        summary="Analýza nie je dostupná.", verdict="unknown", key_points=[],
        assumptions=[], missing_data=["Platná odpoveď analytika."], source_ids=[],
    )


async def run_analysts(
    proposal: Proposal, context: PreparedContext, figures: BudgetFigures, *, call_llm: CallLLM,
    judge_feedback: JudgeReview | None = None,
) -> list[AnalystResult]:
    async def invoke(role, analyst):
        for attempt in range(2):
            try:
                result = AnalystResult.model_validate(await analyst(
                    proposal, context, figures, call_llm=call_llm, judge_feedback=judge_feedback,
                ))
                if result.role != role or result.availability != "ok":
                    raise ValueError("Invalid analyst role or availability")
                validate_source_ids(result, context)
                return result
            except LLMConfigurationError:
                raise
            except Exception:
                if attempt == 1:
                    raise

    # A retry belongs only to its failed role; successful siblings are retained.
    outcomes = await asyncio.gather(*(
        invoke(role, analyst) for role, analyst in ANALYSTS.items()
    ), return_exceptions=True)
    results = []
    for role, outcome in zip(ANALYSTS, outcomes):
        if isinstance(outcome, asyncio.CancelledError):
            raise outcome
        if isinstance(outcome, LLMConfigurationError):
            raise AssessmentError("Konfigurácia LLM nie je platná. Skontrolujte nastavenia backendu.", 503) from None
        results.append(_unavailable_analyst(role) if isinstance(outcome, Exception) else outcome)
    return results


async def run_assessment(
    proposal: Proposal, context: PreparedContext, *, call_llm: CallLLM,
    review_stages: ReviewStages,
) -> Report:
    """Estimate cost once, then keep inputs fixed for one scored round."""
    # Ignore the legacy user cost field; estimate once before all analyst rounds.
    proposal = proposal.model_copy(update={"estimated_cost": None})
    estimate = await estimate_cost(proposal, context, call_llm=call_llm)
    figures = calculate_budget(proposal.model_copy(update={"estimated_cost": estimate.estimated_cost}))

    def payload():
        # Fresh plain dictionaries protect original inputs from a stage's mutations.
        return {
            "proposal": proposal.model_dump(mode="json"),
            "context": context.model_dump(mode="json"),
            "cost_estimate": estimate.model_dump(mode="json"),
            "budget_figures": figures.model_dump(mode="json"),
            "results": [result.model_dump(mode="json") for result in results],
        }

    judge_call, recommendation_call = review_stages
    results = await run_analysts(proposal, context, figures, call_llm=call_llm)
    try:
        judge = JudgeReview.model_validate(await judge_call(payload()))
        if judge.availability == "ok" and len(judge.scores) != 20:
            raise ValueError("Incomplete scorecard")
        known_sources = {source.id for source in context.sources}
        if any(set(score.source_ids) - known_sources for score in judge.scores):
            raise ValueError("Unknown score source")
    except asyncio.CancelledError:
        raise
    except LLMConfigurationError:
        raise AssessmentError("Konfigurácia LLM nie je platná. Skontrolujte nastavenia backendu.", 503) from None
    except Exception:
        judge = unavailable_judge_review()
    scoring = summarize_scores(judge, figures, results)
    judge = judge.model_copy(update={"project_outcome": outcome_for(scoring)})

    if judge.availability == "unavailable":
        recommendation = Recommendation(
            outcome="INSUFFICIENT_EVIDENCE",
            rationale=["Bez dostupnej kontroly Judge nie je možné uzavrieť posúdenie."],
            changes_or_next_steps=["Skúste nové posúdenie neskôr."],
            limitations=["Judge je nedostupný; nejde o dokončenú kontrolu."],
        )
    else:
        try:
            recommendation = Recommendation.model_validate(await recommendation_call({
                **payload(), "judge_review": judge.model_dump(mode="json"),
            }))
        except asyncio.CancelledError:
            raise
        except LLMConfigurationError:
            raise AssessmentError("Konfigurácia LLM nie je platná. Skontrolujte nastavenia backendu.", 503) from None
        except Exception:
            raise AssessmentError("Záverečné odporúčanie zlyhalo alebo má neplatný formát.") from None

    try:
        return Report(
            proposal=proposal, context=context, results=results, judge_review=judge,
            recommendation=recommendation, cost_estimate=estimate, budget_analysis=calculate_budget_analysis(estimate, figures.available_budget), budget_figures=figures, mode="live", analysis_rounds=1, scoring=scoring,
        )
    except ValidationError:
        raise AssessmentError("Výsledný report nezodpovedá spoločnému formátu.") from None
