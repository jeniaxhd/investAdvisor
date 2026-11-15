import rubric from "../../../shared/rubric.json" with { type: "json" };
import type { Report, ScoreSummary } from "./types.ts";
export { rubric };
export const groupLabels: Record<string, string> = {
  demand: "Dopyt", location: "Lokalita", economics: "Ekonomika", budget: "Rozpočet", judge: "Celkové posúdenie",
};
export const decisionLabels = {
  ACCEPTED: "Odporúčané na ďalšiu prípravu",
  NOT_RECOMMENDED: "Zámer sa v tejto podobe neodporúča",
  INSUFFICIENT_EVIDENCE: "Rozhodnutie nie je možné dokončiť",
};
// Used only for the one local saved budget variation. Live summaries come from backend.
export function summarizeScores(report: Report): ScoreSummary {
  const { judge_review: judge, budget_figures: figures, results } = report;
  const complete = judge.scores.length === 20;
  const average = complete ? judge.scores.reduce((sum, s) => sum + s.score, 0) / 20 : null;
  const group_averages = complete ? Object.fromEntries(Object.keys(groupLabels).map(group => [group,
    judge.scores.filter(s => rubric.find(c => c.id === s.criterion)?.group === group).reduce((sum, s) => sum+s.score, 0)/4,
  ])) : {};
  let decision: ScoreSummary["decision"];
  if (judge.availability !== "ok" || !complete || results.some(r => r.availability !== "ok")) decision="INSUFFICIENT_EVIDENCE";
  else if (average! < 7 || judge.blockers.length || (figures.budget_gap ?? 0)>0 || judge.issues.some(i=>i.severity==="error")) decision="NOT_RECOMMENDED";
  else if (judge.status==="INSUFFICIENT_EVIDENCE" || figures.estimated_cost===null || figures.available_budget===null) decision="INSUFFICIENT_EVIDENCE";
  else decision="ACCEPTED";
  return { average, threshold:7, group_averages, criterion_count:judge.scores.length, decision,
    reasons:[`Priemer ${average?.toFixed(2) ?? "neznámy"}/10; hranica 7,00/10.`,
      "Pri zmene rozpočtu na 30 000 EUR zostáva nepokrytých 90 000 EUR; hodnotenie sa ukončuje."] };
}


export function assessmentScore(report: Report): number | null {
  // A categorical verdict is not a numeric assessment. Legacy reports have no score.
  return report.judge_review.availability === "ok"
    ? report.recommendation.score ?? null
    : null;
}
