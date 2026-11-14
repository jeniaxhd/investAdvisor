import baselineJson from "../../../examples/report.json" with { type: "json" };
import unavailableJson from "../../../examples/report-unavailable.json" with { type: "json" };
import missingDataJson from "../../../examples/report-missing-data.json" with { type: "json" };
import judgeWarningJson from "../../../examples/report-judge-warning.json" with { type: "json" };
import { localizeSavedReport } from "./english.ts";
import type { Report } from "./types.ts";

// Use #3's actual wire examples directly, so schema changes break our checks.
// These are prewritten synthetic scenarios, not captured model responses.
const baseline = localizeSavedReport(baselineJson as Report);
const unavailable = localizeSavedReport(unavailableJson as Report);
const missingData = localizeSavedReport(missingDataJson as Report);

// A fixed UI-only variation. Only the supplied budget and its assessment change.
const lowBudget: Report = structuredClone(baseline);
lowBudget.proposal.available_budget = 30000;
lowBudget.budget_figures.available_budget = 30000;
lowBudget.budget_figures.budget_gap = 90000;
const budget = lowBudget.results.find((result) => result.role === "budget");
if (!budget) throw new Error("Saved demo has no budget result");
budget.summary = "EUR 90,000 of the supplied estimated cost remains unfunded.";
budget.key_points = [
  "Supplied costs: EUR 120,000; available budget: EUR 30,000.",
  "The funding gap is EUR 90,000. Additional funding is unconfirmed.",
];
lowBudget.judge_review.project_outcome = "REJECT";
lowBudget.judge_review.summary =
  "Do not proceed with this funding. Demand and site evidence remain incomplete.";
lowBudget.recommendation.outcome = "REJECT";
lowBudget.recommendation.rationale = [
  "Do not proceed under the current funding arrangement.",
  "The EUR 90,000 funding gap is not covered. Additional funding is unconfirmed.",
  "Demand, feasibility and operating costs remain unsubstantiated.",
];

export const scenarios = {
  baseline: {
    label: "Trailhead parking · baseline",
    report: baseline,
  },
  low_budget: { label: "Same proposal · lower budget", report: lowBudget },
  unavailable: {
    label: "Unavailable Judge · failure scenario",
    report: unavailable,
  },
  missing_data: {
    label: "Missing budget · unknown data",
    report: missingData,
  },
  judge_warning: {
    label: "Unsupported claim · Judge warning",
    report: localizeSavedReport(judgeWarningJson as Report),
  },
} as const;
export type ScenarioId = keyof typeof scenarios;
export const getSavedReport = (id: ScenarioId): Report =>
  structuredClone(scenarios[id].report);
