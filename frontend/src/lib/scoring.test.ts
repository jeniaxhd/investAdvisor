import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { getSavedReport } from "./fixtures.ts";
import { assessmentScore } from "./scoring.ts";
import { parseReport } from "./report.ts";

describe("backend assessment scores", () => {
  it("never substitutes 20/100 for a negative legacy verdict", () => {
    const report = structuredClone(getSavedReport("baseline"));
    report.results.forEach((result) => { result.verdict = "negative"; });
    assert.equal(assessmentScore(report), null);
  });
  it("preserves different backend scores, including zero and 100", () => {
    for (const score of [0, 37, 81, 100]) {
      const report = structuredClone(getSavedReport("baseline"));
      report.recommendation.score = score;
      report.recommendation.score_reason = "Assessment based on the supplied evidence.";
      assert.equal(assessmentScore(parseReport(report)), score);
    }
  });
  it("rejects scores outside the 0–100 scale", () => {
    for (const score of [-1, 101, "20", NaN]) {
      const report = structuredClone(getSavedReport("baseline"));
      Object.assign(report.recommendation, { score });
      assert.throws(() => parseReport(report));
    }
  });
  it("accepts a backend cost estimate different from the user's old cost field", () => {
    const report = structuredClone(getSavedReport("baseline"));
    report.mode = "live";
    report.proposal.estimated_cost = null;
    assert.equal(parseReport(report).budget_figures.estimated_cost, 120000);
  });
});
import { modelOutput } from "./models.ts";
import { test } from "node:test";
test("live reports never use fixture model simulations", () => {
 const report = structuredClone(getSavedReport("baseline")); report.mode = "live";
 for (const role of ["demand", "location", "economics", "budget"] as const)
  assert.equal(modelOutput(report, role), null);
});
