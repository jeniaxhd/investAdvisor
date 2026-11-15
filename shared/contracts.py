"""Small Pydantic v2 contracts shared by backend, context preparation and UI."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from .rubric import CRITERIA

Role = Literal["demand", "location", "economics", "budget"]
Outcome = Literal["SUPPORT", "MODIFY", "REJECT", "INSUFFICIENT_EVIDENCE"]
Money = Annotated[float, Field(ge=0, allow_inf_nan=False, strict=True)]
Text = Annotated[str, Field(min_length=1)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Proposal(Contract):
    description: Text
    location: Text
    estimated_cost: Money | None
    available_budget: Money | None
    currency: Currency
    goals: list[Text] = Field(default_factory=list)


class Source(Contract):
    id: Text
    title: Text
    url: HttpUrl | None = None


class ContextNote(Contract):
    text: Text
    kind: Literal["observed", "assumed", "synthetic"]
    source_ids: list[Text]

    @model_validator(mode="after")
    def observed_needs_source(self):
        if self.kind == "observed" and not self.source_ids:
            raise ValueError("An observed note needs at least one supplied source ID")
        return self


class SimilarProject(ContextNote):
    title: Text
    location: Text
    amount: Money | None
    amount_type: Literal["total_cost", "grant", "unknown"]
    currency: Currency | None

    @model_validator(mode="after")
    def amount_needs_currency(self):
        if self.amount is not None and self.currency is None:
            raise ValueError("A comparable amount needs an explicit currency")
        return self


class Statistic(ContextNote):
    label: Text
    value: Annotated[float, Field(allow_inf_nan=False, strict=True)]
    unit: Text
    period: Text
    scope: Text


class PreparedContext(Contract):
    region_summary: ContextNote
    demand_notes: list[ContextNote]
    location_environment_notes: list[ContextNote]
    cost_notes: list[ContextNote]
    funding_notes: list[ContextNote]
    similar_projects: list[SimilarProject]
    sources: list[Source]
    statistics: list[Statistic] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_sources(self):
        ids = [source.id for source in self.sources]
        if len(ids) != len(set(ids)):
            raise ValueError("Source IDs must be unique")
        notes = [self.region_summary, *self.demand_notes,
                 *self.location_environment_notes, *self.cost_notes,
                 *self.funding_notes, *self.similar_projects, *self.statistics]
        for note in notes:
            unknown = set(note.source_ids) - set(ids)
            if unknown:
                raise ValueError(f"Unknown context source IDs: {sorted(unknown)}")
        return self


class BudgetFigures(Contract):
    estimated_cost: Money | None
    available_budget: Money | None
    budget_gap: Money | None
    currency: Currency

    @model_validator(mode="after")
    def check_gap(self):
        # Validation only. #13 computes this in backend code before LLM calls.
        if self.estimated_cost is None or self.available_budget is None:
            if self.budget_gap is not None:
                raise ValueError("Budget gap must be null when an input is unknown")
        else:
            expected = max(Decimal(0), Decimal(str(self.estimated_cost))
                           - Decimal(str(self.available_budget)))
            if self.budget_gap is None or Decimal(str(self.budget_gap)) != expected:
                raise ValueError("Budget gap does not match the supplied inputs")
        return self


class AnalystResult(Contract):
    role: Role
    availability: Literal["ok", "unavailable"] = "ok"
    error: Text | None = None
    summary: Text
    verdict: Literal["positive", "mixed", "negative", "unknown"]
    key_points: list[Text]
    assumptions: list[Text]
    missing_data: list[Text]
    source_ids: list[Text]

    @model_validator(mode="after")
    def check_availability(self):
        if self.availability == "unavailable":
            if self.error is None or self.verdict != "unknown":
                raise ValueError("Unavailable analyst needs an error and unknown verdict")
            if self.key_points or self.assumptions or self.source_ids:
                raise ValueError("Unavailable analyst must not supply analysis or citations")
        elif self.error is not None:
            raise ValueError("Successful analyst must not have an error")
        return self


class JudgeIssue(Contract):
    role: Literal["demand", "location", "economics", "budget", "all"]
    severity: Literal["warning", "error"]
    message: Text


class CriterionScore(Contract):
    criterion: Text
    score: Annotated[int, Field(ge=1, le=10, strict=True)]
    reasoning: Text
    evidence_kind: Literal["observed", "assumed", "synthetic", "unknown", "assessment"]
    source_ids: list[Text]

    @model_validator(mode="after")
    def check_criterion(self):
        if self.criterion not in CRITERIA:
            raise ValueError("Unknown scoring criterion")
        # Judge criteria assess the supplied analyses and inputs, not new external observations.
        if CRITERIA[self.criterion]["group"] == "judge" and self.evidence_kind == "observed" and not self.source_ids:
            self.evidence_kind = "assessment"
        if self.evidence_kind == "assessment" and CRITERIA[self.criterion]["group"] != "judge":
            raise ValueError("Internal assessment provenance is reserved for Judge criteria")
        if self.evidence_kind == "observed" and not self.source_ids:
            raise ValueError("Observed scoring evidence needs a source")
        return self


class JudgeReview(Contract):
    availability: Literal["ok", "unavailable"] = "ok"
    error: Text | None = None
    status: Literal["PASS", "WARN", "INSUFFICIENT_EVIDENCE"]
    project_outcome: Outcome
    issues: list[JudgeIssue]
    summary: Text
    limitations: list[Text]
    scores: list[CriterionScore] = Field(default_factory=list)
    blockers: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_availability(self):
        if self.availability == "unavailable":
            if (self.error is None or self.status != "INSUFFICIENT_EVIDENCE"
                    or self.project_outcome != "INSUFFICIENT_EVIDENCE" or self.issues):
                raise ValueError("Unavailable Judge cannot imply a completed review")
        elif self.error is not None:
            raise ValueError("Successful Judge must not have an error")
        if self.status == "PASS" and self.issues:
            raise ValueError("A PASS review must not contain quality issues")
        if self.availability == "unavailable" and (self.scores or self.blockers):
            raise ValueError("Unavailable Judge cannot score a project")
        if self.scores and (len(self.scores) != len(CRITERIA) or
                            {s.criterion for s in self.scores} != set(CRITERIA)):
            raise ValueError("Judge must score each of the 20 criteria exactly once")
        return self


class ScoreSummary(Contract):
    average: float | None
    threshold: Literal[7.0] = 7.0
    group_averages: dict[str, float]
    criterion_count: int
    decision: Literal["ACCEPTED", "NOT_RECOMMENDED", "INSUFFICIENT_EVIDENCE"]
    reasons: list[Text]


class Recommendation(Contract):
    outcome: Outcome
    rationale: list[Text]
    changes_or_next_steps: list[Text]
    limitations: list[Text]


def validate_source_ids(result: AnalystResult, context: PreparedContext) -> None:
    """Use after each parsed LLM result; never silently accept invented IDs."""
    unknown = set(result.source_ids) - {source.id for source in context.sources}
    if unknown:
        raise ValueError(f"Unknown analyst source IDs: {sorted(unknown)}")


class Report(Contract):
    proposal: Proposal
    context: PreparedContext
    results: list[AnalystResult] = Field(min_length=4, max_length=4)
    judge_review: JudgeReview
    recommendation: Recommendation
    budget_figures: BudgetFigures
    mode: Literal["live", "saved_demo"]
    analysis_rounds: int = Field(default=1, ge=1, le=3, strict=True)
    scoring: ScoreSummary | None = None

    @model_validator(mode="after")
    def check_report(self):
        if {result.role for result in self.results} != {
                "demand", "location", "economics", "budget"}:
            raise ValueError("Report needs exactly one result per analyst role")
        for result in self.results:
            validate_source_ids(result, self.context)
        source_ids = {s.id for s in self.context.sources}
        for score in self.judge_review.scores:
            if set(score.source_ids) - source_ids:
                raise ValueError("Unknown score source IDs")
        for field in ("estimated_cost", "available_budget", "currency"):
            if getattr(self.proposal, field) != getattr(self.budget_figures, field):
                raise ValueError(f"Report budget {field} differs from original proposal")
        if (self.judge_review.availability == "unavailable"
                and self.recommendation.outcome != "INSUFFICIENT_EVIDENCE"):
            raise ValueError("Unavailable Judge requires INSUFFICIENT_EVIDENCE")
        if self.scoring is not None:
            from .scoring import summarize_scores, outcome_for
            expected = summarize_scores(self.judge_review, self.budget_figures, self.results)
            if self.scoring != expected:
                raise ValueError("Scoring summary differs from the deterministic decision")
            if self.recommendation.outcome != outcome_for(expected):
                raise ValueError("Recommendation contradicts the score threshold or blockers")
        return self
