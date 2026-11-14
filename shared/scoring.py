"""Deterministic recommendation gate. Scores are judgments, never measured ROI."""
from collections.abc import Sequence
from .contracts import AnalystResult, BudgetFigures, JudgeReview, ScoreSummary
from .rubric import CRITERIA, THRESHOLD


def summarize_scores(judge: JudgeReview, figures: BudgetFigures,
                     results: Sequence[AnalystResult]) -> ScoreSummary:
    scores = judge.scores
    complete = len(scores) == len(CRITERIA)
    average = sum(s.score for s in scores) / len(CRITERIA) if complete else None
    groups = {
        group: sum(s.score for s in scores if CRITERIA[s.criterion]["group"] == group) / 4
        for group in ("demand", "location", "economics", "budget", "judge")
    } if complete else {}
    reasons = []
    if judge.availability != "ok" or not complete:
        decision = "INSUFFICIENT_EVIDENCE"
        reasons.append("Chýba dostupné a úplné bodové hodnotenie Judge; rozhodnutie nemožno dokončiť.")
    elif any(r.availability != "ok" for r in results):
        decision = "INSUFFICIENT_EVIDENCE"
        reasons.append("Aspoň jedna zo štyroch analýz nie je dostupná; skóre nemôže znamenať prijatie.")
    else:
        reasons.append(f"Priemer {average:.2f}/10 z 20 rovnako vážených kritérií; hranica je {THRESHOLD:.2f}/10.")
        blockers = list(judge.blockers)
        if figures.budget_gap is not None and figures.budget_gap > 0:
            blockers.append(f"Nepokryté náklady {figures.budget_gap:g} {figures.currency} podľa dodaných vstupov.")
        if any(issue.severity == "error" for issue in judge.issues):
            blockers.append("Kontrola obsahuje nevyriešenú závažnú chybu v podkladoch alebo analýzach.")
        if average < THRESHOLD or blockers:
            decision = "NOT_RECOMMENDED"
            reasons.append("Návrh sa v tejto podobe neodporúča; hodnotenie sa ukončuje bez automatického opakovania.")
            reasons.extend(blockers)
        elif (judge.status == "INSUFFICIENT_EVIDENCE" or figures.estimated_cost is None
              or figures.available_budget is None):
            decision = "INSUFFICIENT_EVIDENCE"
            reasons.append("Bodová hranica bola splnená, ale chýbajú rozhodujúce podklady alebo vstupné náklady/rozpočet.")
        else:
            decision = "ACCEPTED"
            reasons.append("Bodová hranica bola splnená bez kritickej prekážky: odporúča sa ďalšia príprava zámeru.")
    return ScoreSummary(average=average, group_averages=groups,
                        criterion_count=len(scores), decision=decision, reasons=reasons)


def outcome_for(summary: ScoreSummary) -> str:
    return {"ACCEPTED": "SUPPORT", "NOT_RECOMMENDED": "REJECT",
            "INSUFFICIENT_EVIDENCE": "INSUFFICIENT_EVIDENCE"}[summary.decision]
