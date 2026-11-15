import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { getSavedReport, scenarios } from "./fixtures.ts";
import {
  money,
  parseReport,
  requestAssessment,
  safeSourceUrl,
  validateProposal,
} from "./report.ts";

test("saved scenarios retain consistent supplied figures and visibly synthetic evidence", () => {
  for (const id of Object.keys(scenarios) as (keyof typeof scenarios)[]) {
    const report = parseReport(getSavedReport(id));
    assert.equal(report.mode, "saved_demo");
    assert.equal(
      report.budget_figures.estimated_cost,
      report.proposal.estimated_cost,
    );
    assert.equal(
      report.budget_figures.available_budget,
      report.proposal.available_budget,
    );
    assert.equal(
      report.budget_figures.budget_gap,
      report.proposal.estimated_cost === null ||
        report.proposal.available_budget === null
        ? null
        : Math.max(
            0,
            report.proposal.estimated_cost - report.proposal.available_budget,
          ),
    );
    if (!id.startsWith("cottage")) {
      assert.equal(report.context.region_summary.kind, "synthetic");
      assert.ok(report.context.sources.every((source) => !source.url));
    } else {
      assert.equal(report.context.region_summary.kind, "observed");
      assert.equal(report.context.statistics?.length, 12);
    }
  }
  const baseline = getSavedReport("baseline");
  const lower = getSavedReport("low_budget");
  assert.deepEqual(lower.results.slice(0, 3), baseline.results.slice(0, 3));
  assert.deepEqual(lower.context, baseline.context);
  assert.equal(lower.budget_figures.budget_gap, 90000);
  assert.equal(lower.recommendation.outcome, "REJECT");
});

test("all upstream #3 JSON reports are accepted directly without a custom backend adapter", () => {
  for (const name of [
    "report.json",
    "report-missing-data.json",
    "report-unavailable.json",
  ]) {
    const input = JSON.parse(
      readFileSync(
        new URL(`../../../examples/${name}`, import.meta.url),
        "utf8",
      ),
    );
    assert.deepEqual(parseReport(input), input);
  }
});

test("source references, supplied-input consistency and the round limit are validated", () => {
  const badSource = getSavedReport("baseline");
  badSource.results[0].source_ids = ["made-up-source"];
  assert.throws(() => parseReport(badSource));
  const badBudget = getSavedReport("baseline");
  badBudget.budget_figures.available_budget = 1;
  assert.throws(() => parseReport(badBudget));
  const unknownGap = getSavedReport("missing_data");
  unknownGap.budget_figures.budget_gap = 0;
  assert.throws(() => parseReport(unknownGap));
  for (const rounds of [0, 4, 1.5]) {
    assert.throws(() =>
      parseReport({ ...getSavedReport("baseline"), analysis_rounds: rounds }),
    );
  }
});

test("quality status and project outcome remain independent", () => {
  const report = getSavedReport("baseline");
  report.judge_review.status = "PASS";
  report.judge_review.project_outcome = "REJECT";
  report.recommendation.outcome = "REJECT";
  assert.equal(parseReport(report).judge_review.status, "PASS");
  report.judge_review.issues = [
    { role: "all", severity: "warning", message: "Kontrola obsahuje výhradu." },
  ];
  assert.throws(() => parseReport(report));
});

test("unavailable analysts must retain their errors without invented findings", () => {
  const report = getSavedReport("unavailable");
  const failed = report.results.find(
    (result) => result.availability === "unavailable",
  )!;
  assert.ok(parseReport(report).results.some((result) => result.error));
  failed.key_points = ["Vymyslené úspešné zistenie."];
  assert.throws(() => parseReport(report));
});

test("invalid reports cannot render a plausible partial or duplicated four-role assessment", () => {
  assert.throws(() => parseReport({}));
  const report = getSavedReport("baseline");
  report.results[3] = report.results[0];
  assert.throws(() => parseReport(report));
  const malformed = { ...getSavedReport("baseline"), judge_review: null };
  assert.throws(() => parseReport(malformed));
});

test("an unavailable Judge cannot be presented as a passed review or supported recommendation", () => {
  const report = getSavedReport("unavailable");
  assert.equal(
    parseReport(report).recommendation.outcome,
    "INSUFFICIENT_EVIDENCE",
  );
  report.recommendation.outcome = "SUPPORT";
  assert.throws(() => parseReport(report), /Judge/);
  report.recommendation.outcome = "INSUFFICIENT_EVIDENCE";
  report.judge_review.status = "PASS";
  assert.throws(() => parseReport(report), /Judge/);
});

test("unknown amounts stay null while negative, missing, and non-finite inputs are rejected", () => {
  const proposal = getSavedReport("baseline").proposal;
  assert.equal(
    validateProposal({
      ...proposal,
      estimated_cost: null,
      available_budget: null,
    }),
    true,
  );
  for (const value of [-1, Infinity, NaN, undefined, "85000"]) {
    assert.equal(
      validateProposal({ ...proposal, estimated_cost: value }),
      false,
    );
  }
  assert.equal(validateProposal({ ...proposal, location: "   " }), false);
  assert.equal(money(null, "EUR"), "Unknown");
  assert.match(money(85000.25, "EUR"), /85,000\.25/);
});

test("edited saved inputs cannot reuse an unrelated fixed report", async () => {
  const proposal = getSavedReport("baseline").proposal;
  await assert.rejects(
    requestAssessment(
      { ...proposal, available_budget: 1 },
      "saved_demo",
      "baseline",
      new AbortController().signal,
    ),
    /Restore/,
  );
});

test("saved loading is abortable", async () => {
  const controller = new AbortController();
  const pending = requestAssessment(
    getSavedReport("baseline").proposal,
    "saved_demo",
    "baseline",
    controller.signal,
  );
  controller.abort();
  await assert.rejects(pending, { name: "AbortError" });
});

test("live mode sends a single proposal request and preserves a server-labelled saved fallback", async (t) => {
  const expected = getSavedReport("baseline");
  const fetchMock = t.mock.method(
    globalThis,
    "fetch",
    async (url: RequestInfo | URL, options?: RequestInit) => {
      assert.equal(url, "/assess");
      assert.equal(options?.method, "POST");
      assert.deepEqual(JSON.parse(options?.body as string), { ...expected.proposal, estimated_cost: null });
      assert.equal(
        (options?.headers as Record<string, string>)["Accept-Language"],
        "en-GB",
      );
      return new Response(JSON.stringify(expected), { status: 200 });
    },
  );
  const result = await requestAssessment(
    expected.proposal,
    "live",
    "baseline",
    new AbortController().signal,
  );
  assert.equal(result.mode, "saved_demo");
  assert.equal(fetchMock.mock.callCount(), 1);
});

test("live server failures and non-JSON responses remain errors instead of silently falling back", async (t) => {
  const proposal = getSavedReport("baseline").proposal;
  const fetchMock = t.mock.method(
    globalThis,
    "fetch",
    async () => new Response("", { status: 503 }),
  );
  await assert.rejects(
    requestAssessment(
      proposal,
      "live",
      "baseline",
      new AbortController().signal,
    ),
    /HTTP 503/,
  );
  fetchMock.mock.mockImplementation(
    async () => new Response("<html>Error</html>", { status: 200 }),
  );
  await assert.rejects(
    requestAssessment(
      proposal,
      "live",
      "baseline",
      new AbortController().signal,
    ),
    /JSON/,
  );
  fetchMock.mock.mockImplementation(
    async () => new Response("{}", { status: 200 }),
  );
  await assert.rejects(
    requestAssessment(
      proposal,
      "live",
      "baseline",
      new AbortController().signal,
    ),
    /incomplete/,
  );
});

test("only ordinary web source links become clickable", () => {
  assert.equal(
    safeSourceUrl("https://example.com/project"),
    "https://example.com/project",
  );
  for (const value of [
    "javascript:alert(1)",
    "data:text/html,test",
    "file:///C:/secret",
    "/relative",
    undefined,
  ]) {
    assert.equal(safeSourceUrl(value), undefined);
  }
});

test("live errors display the backend explanation and keep fallback explicit", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(
    JSON.stringify({ detail: "Konfigurácia LLM nie je platná. Skontrolujte nastavenia backendu." }),
    { status: 503, headers: { "Content-Type": "application/json" } },
  ));
  await assert.rejects(requestAssessment(
    getSavedReport("baseline").proposal, "live", "baseline", new AbortController().signal,
  ), /configuration.*HTTP 503/);
});


test("scorecard rejects changed threshold, average, duplicate criteria and inflated acceptance", () => {
  for (const mutation of [
    (r: ReturnType<typeof getSavedReport>) => { r.scoring!.average = 10; },
    (r: ReturnType<typeof getSavedReport>) => { r.scoring!.threshold = 6 as 7; },
    (r: ReturnType<typeof getSavedReport>) => { r.judge_review.scores[19] = r.judge_review.scores[0]; },
    (r: ReturnType<typeof getSavedReport>) => { r.judge_review.scores[0].score = 11; },
    (r: ReturnType<typeof getSavedReport>) => { r.judge_review.scores[0].source_ids = ["invented"]; },
    (r: ReturnType<typeof getSavedReport>) => { r.recommendation.outcome = "SUPPORT"; },
  ]) {
    const report=getSavedReport("cottage"); mutation(report); assert.throws(()=>parseReport(report));
  }
  assert.equal(parseReport(getSavedReport("cottage_accepted")).scoring!.decision, "ACCEPTED");
  assert.equal(parseReport(getSavedReport("cottage")).scoring!.decision, "NOT_RECOMMENDED");
});


test("internal consistency has assessment provenance without a fabricated external citation",()=>{
  const report=getSavedReport("cottage_accepted");
  for (const entry of report.judge_review.scores.filter(s=>["evidence_strength","cross_consistency","delivery_readiness","public_value"].includes(s.criterion))) {entry.evidence_kind="assessment";entry.source_ids=[];}
  const score=report.judge_review.scores.find(s=>s.criterion==="cross_consistency")!;
  assert.equal(parseReport(report).judge_review.scores.find(s=>s.criterion==="cross_consistency")!.evidence_kind,"assessment");
  score.criterion="unmet_need";assert.throws(()=>parseReport(report));
});
