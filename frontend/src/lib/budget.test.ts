import { describe, it } from "node:test";
import assert from "node:assert/strict";
const expect = (actual: unknown) => ({ toBe: (expected: unknown) => assert.equal(actual, expected), toEqual: (expected: unknown) => assert.deepEqual(actual, expected), toBeNull: () => assert.equal(actual, null), toThrow: () => assert.throws(actual as () => unknown) });
import { getSavedReport } from "./fixtures.ts";
import { budgetAnalysis } from "./budget.ts";
import { parseReport } from "./report.ts";

function report() {
  const value = structuredClone(getSavedReport("baseline"));
  value.mode = "live";
  value.proposal.estimated_cost = null;
  value.proposal.available_budget = 100000;
  value.budget_figures = { estimated_cost: 150000, available_budget: 100000, budget_gap: 50000, currency: "EUR" };
  value.cost_estimate = { estimated_cost: 150000, low: 120000, high: 180000, currency: "EUR", basis: "Scope estimate", breakdown: [{ label: "Parking", quantity: 30, unit: "spaces", unit_cost: 5000, total: 150000 }], assumptions: [], missing_data: [], source_ids: [] };
  value.recommendation.improvements = [{ title: "20 spaces", rationale: "Reduce scope", tradeoff: "Lower capacity", cost_line_index: 0, proposed_quantity: 20, proposed_unit_cost: 5000, cost_basis: "Same conditional unit rate", source_ids: [] }];
  return value;
}
describe("budget arithmetic and improvement alternatives", () => {
  it("calculates the gap and coverage from cost and available funding", () => {
    const result = budgetAnalysis(parseReport(report()));
    expect(result.gap).toBe(50000); expect(result.remaining).toBe(0); expect(result.coverage).toBe(66.67);
  });
  it("calculates remaining funds when cost is below budget", () => {
    const value = report(); value.proposal.available_budget = 200000; value.budget_figures.available_budget = 200000; value.budget_figures.budget_gap = 0;
    expect(budgetAnalysis(parseReport(value)).remaining).toBe(50000);
  });
  it("compares low/base/high costs against the same budget", () => {
    expect(budgetAnalysis(report()).range.map((item) => item.gap)).toEqual([20000, 50000, 80000]);
  });
  it("calculates revised cost from the referenced line, not an invented saving", () => {
    const alternative = budgetAnalysis(parseReport(report())).alternatives[0];
    expect(alternative?.saving).toBe(50000); expect(alternative?.cost).toBe(100000); expect(alternative?.gap).toBe(0);
  });
  it("does not add savings from overlapping alternatives", () => {
    const value = report(); const first = value.recommendation.improvements?.[0];
    if (!first) throw new Error("Missing test alternative");
    value.recommendation.improvements?.push({ ...first, proposed_quantity: 25 });
    expect(budgetAnalysis(value).alternatives.map((item) => item.cost)).toEqual([100000, 125000]);
  });
  it("keeps missing costs, missing budgets and zero-cost coverage unknown", () => {
    const value = report(); value.budget_figures.estimated_cost = null;
    expect(budgetAnalysis(value).coverage).toBeNull(); expect(budgetAnalysis(value).alternatives[0]?.cost).toBeNull();
    value.budget_figures.estimated_cost = 0; expect(budgetAnalysis(value).coverage).toBeNull();
    value.budget_figures.available_budget = null; expect(budgetAnalysis(value).remaining).toBeNull();
  });
  it("rejects unknown cost lines and invented citations", () => {
    for (const change of [{ cost_line_index: 8 }, { source_ids: ["invented"] }, { proposed_quantity: -1 }]) {
      const value = report(); Object.assign(value.recommendation.improvements?.[0] ?? {}, change);
      expect(() => parseReport(value)).toThrow();
    }
  });
});