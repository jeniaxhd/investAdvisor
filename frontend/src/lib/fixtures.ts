import baselineJson from "../../../examples/report.json" with { type: "json" };
import unavailableJson from "../../../examples/report-unavailable.json" with { type: "json" };
import missingDataJson from "../../../examples/report-missing-data.json" with { type: "json" };
import judgeWarningJson from "../../../examples/report-judge-warning.json" with { type: "json" };
import cottageJson from "../../../examples/report-cottage.json" with { type: "json" };
import acceptedCottageJson from "../../../examples/report-cottage-accepted.json" with { type: "json" };
import { summarizeScores } from "./scoring.ts";
import type { Report } from "./types.ts";

// Use #3's actual wire examples directly, so schema changes break our checks.
// These are prewritten synthetic scenarios, not captured model responses.
const baseline = baselineJson as Report;
const unavailable = unavailableJson as Report;
const missingData = missingDataJson as Report;

// A fixed UI-only variation. Only the supplied budget and its assessment change.
const lowBudget: Report = structuredClone(baseline);
lowBudget.proposal.available_budget = 30000;
lowBudget.budget_figures.available_budget = 30000;
lowBudget.budget_figures.budget_gap = 90000;
const budget = lowBudget.results.find((result) => result.role === "budget")!;
budget.summary = "Z dodaného odhadu nákladov zostáva nepokrytých 90 000 EUR.";
budget.key_points = [
  "Dodané náklady: 120 000 EUR; dostupný rozpočet: 30 000 EUR.",
  "Rozdiel v tomto syntetickom príklade je 90 000 EUR. Ďalšie financovanie nie je potvrdené.",
];
lowBudget.judge_review.project_outcome = "REJECT";
lowBudget.judge_review.summary =
  "Pri tomto financovaní sa neodporúča pokračovať. Podklady o dopyte a lokalite zostávajú neúplné.";
lowBudget.recommendation.outcome = "REJECT";
lowBudget.recommendation.rationale = [
  "S návrhom pri súčasnom financovaní nepokračujte.",
  "Chýbajúcich 90 000 EUR nie je pokrytých. Ďalšie financovanie nie je potvrdené.",
  "Dopyt, realizovateľnosť a prevádzkové náklady zostávajú nedoložené.",
];
lowBudget.scoring = summarizeScores(lowBudget);

export const scenarios = {
  cottage: { label: "Chata v Novej Sedlici · reálne podklady", report: cottageJson as Report },
  cottage_accepted: { label: "Chata · prijatý hypotetický scenár", report: acceptedCottageJson as Report },
  baseline: {
    label: "Parkovisko pri chodníku · základný príklad",
    report: baseline,
  },
  low_budget: { label: "Rovnaký návrh · nižší rozpočet", report: lowBudget },
  unavailable: {
    label: "Nedostupný Judge · chybový príklad",
    report: unavailable,
  },
  missing_data: {
    label: "Chýbajúci rozpočet · neznáme údaje",
    report: missingData,
  },
  judge_warning: {
    label: "Nepodložené tvrdenie · výhrada Judge",
    report: judgeWarningJson as Report,
  },
} as const;
export type ScenarioId = keyof typeof scenarios;
export const getSavedReport = (id: ScenarioId): Report =>
  structuredClone(scenarios[id].report);
