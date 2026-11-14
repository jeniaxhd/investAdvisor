"""Single-round assessment orchestration; real review adapters await Issue #11."""

import asyncio
from collections.abc import Awaitable, Callable
from decimal import Decimal
import os
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from backend.llm_client import LLMConfigurationError
from investadvisor.analysts import ANALYSTS, CallLLM
from shared.contracts import (
    AnalystResult, BudgetFigures, JudgeReview, PreparedContext, Proposal,
    Recommendation, Report, validate_source_ids,
)

ROOT = Path(__file__).resolve().parents[1]

# Runner-local injection points for offline verification, not guessed #11 interfaces.
# Production adapters must be written against #11's actual functions when available.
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
    path = Path(os.getenv(variable, default))
    return path if path.is_absolute() else ROOT / path


def load_context() -> PreparedContext:
    try:
        text = _local_path("ASSESS_CONTEXT_PATH", "data/poloniny-context.json").read_text(encoding="utf-8")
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
        role=role, availability="unavailable", error="Analytik nevrátil platnú odpoveď v rámci jedného pokusu.",
        summary="Analýza nie je dostupná.", verdict="unknown", key_points=[],
        assumptions=[], missing_data=["Platná odpoveď analytika."], source_ids=[],
    )


async def run_analysts(
    proposal: Proposal, context: PreparedContext, figures: BudgetFigures, *, call_llm: CallLLM,
) -> list[AnalystResult]:
    async def invoke(role, analyst):
        result = AnalystResult.model_validate(await analyst(
            proposal, context, figures, call_llm=call_llm, judge_feedback=None,
        ))
        if result.role != role or result.availability != "ok":
            raise ValueError("Invalid analyst role or availability")
        validate_source_ids(result, context)
        return result

    # Wait for every sibling, including failures. No retry, hidden task or rerun.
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
    """Run once; injected review stages are currently available only in tests."""
    figures = calculate_budget(proposal)
    results = await run_analysts(proposal, context, figures, call_llm=call_llm)

    def payload():
        # Fresh plain dictionaries protect original inputs from a stage's mutations.
        return {
            "proposal": proposal.model_dump(mode="json"),
            "context": context.model_dump(mode="json"),
            "budget_figures": figures.model_dump(mode="json"),
            "results": [result.model_dump(mode="json") for result in results],
        }

    judge_call, recommendation_call = review_stages
    try:
        judge = JudgeReview.model_validate(await judge_call(payload()))
    except asyncio.CancelledError:
        raise
    except Exception:
        judge = JudgeReview(
            availability="unavailable", error="Kontrola Judge zlyhala alebo nevrátila platnú odpoveď.",
            status="INSUFFICIENT_EVIDENCE", project_outcome="INSUFFICIENT_EVIDENCE", issues=[],
            summary="Kontrola Judge nie je dostupná.", limitations=["Výsledky neboli skontrolované Judge."],
        )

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
        except Exception:
            raise AssessmentError("Záverečné odporúčanie zlyhalo alebo má neplatný formát.") from None

    try:
        return Report(
            proposal=proposal, context=context, results=results, judge_review=judge,
            recommendation=recommendation, budget_figures=figures, mode="live", analysis_rounds=1,
        )
    except ValidationError:
        raise AssessmentError("Výsledný report nezodpovedá spoločnému formátu.") from None
