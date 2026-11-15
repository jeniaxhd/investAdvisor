import type { Report } from "./types.ts";

const round = (value: number) => Math.round((value + Number.EPSILON) * 100) / 100;
export function budgetAnalysis(report: Report) {
  const { estimated_cost: cost, available_budget: budget } = report.budget_figures;
  const compare = (value: number | null) => ({
    cost: value,
    gap: value === null || budget === null ? null : round(Math.max(0, value - budget)),
    remaining: value === null || budget === null ? null : round(Math.max(0, budget - value)),
  });
  return {
    ...compare(cost),
    coverage: cost === null || cost === 0 || budget === null ? null : round(budget / cost * 100),
    range: [
      { label: "Low", ...compare(report.cost_estimate?.low ?? null) },
      { label: "Base", ...compare(cost) },
      { label: "High", ...compare(report.cost_estimate?.high ?? null) },
    ],
    alternatives: (report.recommendation.improvements ?? []).map((item) => {
      const line = item.cost_line_index === null ? undefined : report.cost_estimate?.breakdown[item.cost_line_index];
      const revised = line && item.proposed_quantity !== null && item.proposed_unit_cost !== null
        ? round(item.proposed_quantity * item.proposed_unit_cost) : null;
      const saving = line && revised !== null ? round(line.total - revised) : null;
      const total = cost !== null && saving !== null ? round(cost - saving) : null;
      return { ...item, saving, ...compare(total) };
    }),
  };
}