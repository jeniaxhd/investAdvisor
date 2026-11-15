import { getSavedReport } from "./fixtures.ts";
import type { ScenarioId } from "./fixtures.ts";
import { roles } from "./types.ts";
import type { Mode, Proposal, Report } from "./types.ts";
import { rubric, summarizeScores } from "./scoring.ts";

const object = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const strings = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");
const amount = (value: unknown) =>
  value === null ||
  (typeof value === "number" && Number.isFinite(value) && value >= 0);
const oneOf = (value: unknown, options: readonly string[]) =>
  typeof value === "string" && options.includes(value);
const outcomes = [
  "SUPPORT",
  "MODIFY",
  "REJECT",
  "INSUFFICIENT_EVIDENCE",
] as const;
const configuredTimeout = Number(
  import.meta.env?.VITE_ASSESS_TIMEOUT_MS ?? 600000,
);
export const ASSESS_TIMEOUT_MS =
  Number.isFinite(configuredTimeout) && configuredTimeout >= 1000
    ? configuredTimeout
    : 600000;
const note = (value: unknown) =>
  object(value) &&
  typeof value.text === "string" &&
  oneOf(value.kind, ["observed", "assumed", "synthetic"]) &&
  strings(value.source_ids);
const notes = (value: unknown) => Array.isArray(value) && value.every(note);

export function validateProposal(value: unknown): value is Proposal {
  return (
    object(value) &&
    typeof value.description === "string" &&
    !!value.description.trim() &&
    typeof value.location === "string" &&
    !!value.location.trim() &&
    amount(value.estimated_cost) &&
    amount(value.available_budget) &&
    typeof value.currency === "string" &&
    /^[A-Z]{3}$/.test(value.currency) &&
    (value.goals === undefined || strings(value.goals))
  );
}

export function parseReport(value: unknown): Report {
  const invalid = () =>
    new Error(
      "Služba vrátila neúplný alebo neplatný report. Skúste to znova alebo otvorte uložené demo.",
    );
  if (
    !object(value) ||
    !validateProposal(value.proposal) ||
    !oneOf(value.mode, ["live", "saved_demo"]) ||
    !Array.isArray(value.results) ||
    value.results.length !== 4
  )
    throw invalid();
  const context = value.context;
  if (
    !object(context) ||
    !note(context.region_summary) ||
    ![
      "demand_notes",
      "location_environment_notes",
      "cost_notes",
      "funding_notes",
    ].every((key) => notes(context[key])) ||
    !Array.isArray(context.similar_projects) ||
    !context.similar_projects.every(
      (project) =>
        object(project) &&
        note(project) &&
        typeof project.title === "string" &&
        typeof project.location === "string" &&
        amount(project.amount) &&
        oneOf(project.amount_type, ["total_cost", "grant", "unknown"]) &&
        (project.currency === null
          ? project.amount === null
          : typeof project.currency === "string" &&
            /^[A-Z]{3}$/.test(project.currency)),
    ) ||
    !Array.isArray(context.sources) ||
    !context.sources.every(
      (source) =>
        object(source) &&
        typeof source.id === "string" &&
        typeof source.title === "string" &&
        (source.url === undefined ||
          source.url === null ||
          typeof source.url === "string"),
    )
  )
    throw invalid();
  const sourceIds = new Set(context.sources.map((source) => source.id));
  if (sourceIds.size !== context.sources.length) throw invalid();
  const contextNotes = [
    context.region_summary,
    ...(context.demand_notes as unknown[]),
    ...(context.location_environment_notes as unknown[]),
    ...(context.cost_notes as unknown[]),
    ...(context.funding_notes as unknown[]),
    ...context.similar_projects,
  ];
  for (const item of contextNotes) {
    const entry = item as { kind: string; source_ids: string[] };
    if (
      entry.source_ids.some((id) => !sourceIds.has(id)) ||
      (entry.kind === "observed" && !entry.source_ids.length)
    )
      throw invalid();
  }
  if (context.statistics !== undefined && (!Array.isArray(context.statistics) ||
      !context.statistics.every(s => object(s) && note(s) && typeof s.value === "number" &&
        Number.isFinite(s.value) && ["label", "unit", "period", "scope"].every(k => typeof s[k] === "string") &&
        (s.source_ids as string[]).every(id => sourceIds.has(id)) &&
        (s.kind !== "observed" || (s.source_ids as string[]).length > 0)))) throw invalid();
  const seen = new Set<string>();
  const results = [];
  for (const result of value.results) {
    if (
      !object(result) ||
      !oneOf(result.role, roles) ||
      seen.has(result.role as string) ||
      !oneOf(result.verdict, ["positive", "mixed", "negative", "unknown"]) ||
      typeof result.summary !== "string" ||
      !["key_points", "assumptions", "missing_data", "source_ids"].every(
        (key) => strings(result[key]),
      )
    )
      throw invalid();
    const availability =
      result.availability === undefined ? "ok" : result.availability;
    const error = result.error ?? null;
    if (
      !oneOf(availability, ["ok", "unavailable"]) ||
      (availability === "ok"
        ? error !== null
        : typeof error !== "string" ||
          !error.trim() ||
          result.verdict !== "unknown" ||
          (result.key_points as string[]).length > 0 ||
          (result.assumptions as string[]).length > 0 ||
          (result.source_ids as string[]).length > 0) ||
      (result.source_ids as string[]).some((id) => !sourceIds.has(id))
    )
      throw invalid();
    seen.add(result.role as string);
    results.push({ ...result, availability, error });
  }
  const judge = value.judge_review;
  const recommendation = value.recommendation;
  const budget = value.budget_figures;
  if (
    !object(judge) ||
    !oneOf(judge.status, ["PASS", "WARN", "INSUFFICIENT_EVIDENCE"]) ||
    typeof judge.summary !== "string" ||
    !strings(judge.limitations) ||
    !oneOf(judge.project_outcome, outcomes) ||
    !Array.isArray(judge.issues) ||
    !judge.issues.every(
      (issue) =>
        object(issue) &&
        oneOf(issue.role, [...roles, "all"]) &&
        oneOf(issue.severity, ["warning", "error"]) &&
        typeof issue.message === "string",
    )
  )
    throw invalid();
  if (
    !object(recommendation) ||
    !oneOf(recommendation.outcome, outcomes) ||
    !["rationale", "changes_or_next_steps", "limitations"].every((key) =>
      strings(recommendation[key]),
    )
  )
    throw invalid();
  const judgeAvailability =
    judge.availability === undefined ? "ok" : judge.availability;
  const judgeError = judge.error ?? null;
  if (
    !oneOf(judgeAvailability, ["ok", "unavailable"]) ||
    (judgeAvailability === "ok" && judgeError !== null) ||
    (judge.status === "PASS" && judge.issues.length)
  )
    throw invalid();
  if (
    judgeAvailability === "unavailable" &&
    (typeof judgeError !== "string" ||
      !judgeError.trim() ||
      judge.status !== "INSUFFICIENT_EVIDENCE" ||
      judge.project_outcome !== "INSUFFICIENT_EVIDENCE" ||
      judge.issues.length ||
      recommendation.outcome !== "INSUFFICIENT_EVIDENCE")
  ) {
    throw new Error(
      "Kontrola Judge je nedostupná, no odpoveď uvádza hotové posúdenie. Skúste to znova alebo otvorte uložené demo.",
    );
  }
  if (
    !object(budget) ||
    !amount(budget.estimated_cost) ||
    !amount(budget.available_budget) ||
    !amount(budget.budget_gap) ||
    typeof budget.currency !== "string" ||
    !/^[A-Z]{3}$/.test(budget.currency)
  )
    throw invalid();
  for (const key of [
    "estimated_cost",
    "available_budget",
    "currency",
  ] as const) {
    if (budget[key] !== value.proposal[key]) throw invalid();
  }
  if (
    (budget.estimated_cost === null || budget.available_budget === null) &&
    budget.budget_gap !== null
  )
    throw invalid();
  const rounds =
    value.analysis_rounds === undefined ? 1 : value.analysis_rounds;
  if (
    typeof rounds !== "number" ||
    !Number.isInteger(rounds) ||
    rounds < 1 ||
    rounds > 3
  )
    throw invalid();
  if (!Array.isArray(judge.scores) || !strings(judge.blockers)) throw invalid();
  const scored = new Set<string>();
  for (const score of judge.scores) {
    if (!object(score) || typeof score.criterion !== "string" || scored.has(score.criterion) ||
        !rubric.some(c => c.id === score.criterion) || typeof score.score !== "number" ||
        !Number.isInteger(score.score) || score.score < 1 || score.score > 10 ||
        typeof score.reasoning !== "string" || !score.reasoning.trim() ||
        !oneOf(score.evidence_kind, ["observed", "assumed", "synthetic", "unknown", "assessment"]) ||
        !strings(score.source_ids) || score.source_ids.some(id => !sourceIds.has(id)) ||
        (score.evidence_kind === "assessment" && rubric.find(c => c.id === score.criterion)?.group !== "judge") ||
        (score.evidence_kind === "observed" && !score.source_ids.length)) throw invalid();
    scored.add(score.criterion);
  }
  if (judgeAvailability === "ok" ? scored.size !== 20 : scored.size !== 0 || judge.blockers.length > 0) throw invalid();
  const scoring = value.scoring;
  if (!object(scoring) || scoring.threshold !== 7 || !strings(scoring.reasons) || !scoring.reasons.length ||
      !object(scoring.group_averages)) throw invalid();
  const expected = summarizeScores({ ...value, results, judge_review: {
    ...judge, availability: judgeAvailability, error: judgeError,
  } } as Report);
  if (scoring.average !== expected.average || scoring.criterion_count !== expected.criterion_count ||
      scoring.decision !== expected.decision ||
      Object.keys(scoring.group_averages).length !== Object.keys(expected.group_averages).length ||
      Object.entries(expected.group_averages).some(([key, n]) => (scoring.group_averages as Record<string, unknown>)[key] !== n)) throw invalid();
  const expectedOutcome = {ACCEPTED:"SUPPORT", NOT_RECOMMENDED:"REJECT", INSUFFICIENT_EVIDENCE:"INSUFFICIENT_EVIDENCE"}[expected.decision];
  if (recommendation.outcome !== expectedOutcome || judge.project_outcome !== expectedOutcome) throw invalid();
  return {
    ...value,
    results,
    analysis_rounds: rounds,
    judge_review: {
      ...judge,
      availability: judgeAvailability,
      error: judgeError,
    },
  } as Report;
}

export function safeSourceUrl(value?: string | null): string | undefined {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) ? url.href : undefined;
  } catch {
    return undefined;
  }
}

export function matchesSavedProposal(
  proposal: Proposal,
  id: ScenarioId,
): boolean {
  const saved = getSavedReport(id).proposal;
  return [
    "description",
    "location",
    "estimated_cost",
    "available_budget",
    "currency",
    "goals",
  ].every(
    (key) =>
      JSON.stringify(proposal[key as keyof Proposal]) ===
      JSON.stringify(saved[key as keyof Proposal]),
  );
}

export async function requestAssessment(
  proposal: Proposal,
  mode: Mode,
  scenario: ScenarioId,
  signal: AbortSignal,
): Promise<Report> {
  if (!validateProposal(proposal))
    throw new Error(
      "Vyplňte popis a lokalitu. Zadajte nezáporné sumy alebo nechajte neznáme sumy prázdne.",
    );
  if (mode === "saved_demo") {
    if (!matchesSavedProposal(proposal, scenario)) {
      throw new Error(
        "Uložený report patrí ku konkrétnemu príkladu. Obnovte uložené vstupy alebo zmeny posúďte v režime Naživo.",
      );
    }
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => {
        signal.removeEventListener("abort", abort);
        resolve();
      }, 450);
      const abort = () => {
        clearTimeout(timer);
        reject(new DOMException("Aborted", "AbortError"));
      };
      if (signal.aborted) abort();
      else signal.addEventListener("abort", abort, { once: true });
    });
    return parseReport(getSavedReport(scenario));
  }
  const base = (import.meta.env?.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
  let response: Response;
  try {
    response = await fetch(`${base}/assess`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Accept-Language": "sk-SK",
      },
      body: JSON.stringify(proposal),
      signal,
    });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error(
      "Služba posúdenia nie je dostupná. Overte, či beží backend, a skúste to znova alebo použite uložené demo.",
    );
  }
  if (!response.ok) {
    let detail: unknown;
    try {
      const errorBody: unknown = await response.json();
      if (object(errorBody)) detail = errorBody.detail;
    } catch {
      // A proxy may return plain text; keep the status-based message below.
    }
    throw new Error(
      typeof detail === "string" && detail.trim()
        ? `${detail} (HTTP ${response.status}) Skúste to znova alebo použite uložené demo.`
        : `Služba posúdenia vrátila HTTP ${response.status}. Skúste to znova alebo použite uložené demo.`,
    );
  }
  let data: unknown;
  try {
    data = await response.json();
  } catch {
    throw new Error(
      "Služba posúdenia nevrátila JSON. Skúste to znova alebo použite uložené demo.",
    );
  }
  return parseReport(data);
}

export function money(value: number | null, currency: string) {
  if (value === null) return "Neznáme";
  try {
    return new Intl.NumberFormat("sk-SK", {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
      minimumFractionDigits: 0,
    }).format(value);
  } catch {
    return `${value.toLocaleString("sk-SK")} ${currency}`;
  }
}
