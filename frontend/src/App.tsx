import { useEffect, useRef, useState } from "react";
import { Button } from "./components/Button.tsx";
import cottageImage from "./assets/cottage.webp";
import parkingImage from "./assets/parking.webp";
import towerImage from "./assets/tower.webp";
import type { FormEvent, ReactNode } from "react";
import { getSavedReport, scenarios } from "./lib/fixtures.ts";
import type { ScenarioId } from "./lib/fixtures.ts";
import {
  ASSESS_TIMEOUT_MS,
  matchesSavedProposal,
  money,
  requestAssessment,
  safeSourceUrl,
} from "./lib/report.ts";
import { roles } from "./lib/types.ts";
import { modelOutput } from "./lib/models.ts";
import { assessmentScore } from "./lib/scoring.ts";
import { budgetAnalysis } from "./lib/budget.ts";
import type { ModelOutput } from "./lib/models.ts";
import { AssessmentServiceError, presentAssessmentError } from "./lib/assessment-errors.ts";
import type {
  AnalystResult,
  Mode,
  Proposal,
  Report,
  Role,
  ContextNote,
  PreparedContext,
} from "./lib/types.ts";

type IconName =
  | "leaf"
  | "arrow"
  | "pin"
  | "people"
  | "chart"
  | "wallet"
  | "check"
  | "alert"
  | "file";
function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  const paths: Record<IconName, ReactNode> = {
    leaf: (
      <>
        <path d="M20 4c-8-2-15 1-15 8a7 7 0 0 0 7 7c7 0 9-8 8-15Z" />
        <path d="m4 21 11-11M9 16v-5m0 5h5" />
      </>
    ),
    arrow: (
      <>
        <path d="M4 12h15m-6-6 6 6-6 6" />
      </>
    ),
    pin: (
      <>
        <path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0Z" />
        <circle cx="12" cy="10" r="2.5" />
      </>
    ),
    people: (
      <>
        <circle cx="9" cy="8" r="3" />
        <path d="M3 20v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6m2 3a5 5 0 0 1 3 6" />
      </>
    ),
    chart: (
      <>
        <path d="M4 4v16h17M8 15l4-5 4 2 5-7" />
      </>
    ),
    wallet: (
      <>
        <path d="M20 8V5H5a2 2 0 0 0 0 4h16v11H5a2 2 0 0 1-2-2V7m18 5h-6v5h6" />
        <path d="M17 14.5h.1" />
      </>
    ),
    check: <path d="m5 12 4 4L19 6" />,
    alert: (
      <>
        <path d="m12 3 10 18H2L12 3Z" />
        <path d="M12 9v5m0 3v.1" />
      </>
    ),
    file: (
      <>
        <path d="M14 3H5v18h14V8l-5-5Z" />
        <path d="M14 3v6h5M8 13h8m-8 4h5" />
      </>
    ),
  };
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name]}
    </svg>
  );
}
const roleIcons: Record<Role, IconName> = {
  demand: "people",
  location: "pin",
  economics: "chart",
  budget: "wallet",
};
const roleLabels: Record<Role, string> = {
  demand: "Demand",
  location: "Location",
  economics: "Economics",
  budget: "Budget",
};
const sourceLabels = {
  observed: "Observed",
  assumed: "Assumed",
  synthetic: "Prepared",
};
const outcomeLabels = {
  SUPPORT: "Support",
  MODIFY: "Modify",
  REJECT: "Reject",
  INSUFFICIENT_EVIDENCE: "Insufficient evidence",
};
const verdicts = {
  positive: "Favourable",
  mixed: "Mixed",
  negative: "Risk",
  unknown: "Unknown",
};
const outcomes = {
  SUPPORT: "Proceed with the proposal",
  MODIFY: "Revise before deciding",
  REJECT: "Do not proceed as proposed",
  INSUFFICIENT_EVIDENCE: "Insufficient evidence to decide",
};

function TextList({ items }: { items: string[] }) {
  return (
    <ul className="text-list">
      {items.map((text, i) => (
        <li key={i}>{text}</li>
      ))}
    </ul>
  );
}

function AnalystCard({
  result,
  index,
}: {
  result: AnalystResult;
  index: number;
}) {
  return (
    <article className="analyst-card">
      <div className="card-top">
        <span className="role-icon">
          <Icon name={roleIcons[result.role]} />
        </span>
        <span className="step-number">0{index + 1}</span>
      </div>
      <div className="card-heading">
        <h3>{roleLabels[result.role]}</h3>
        <span className={`badge ${result.verdict}`}>
          {result.availability === "unavailable"
            ? "Unavailable"
            : verdicts[result.verdict]}
        </span>
      </div>
      <p className="analyst-summary">{result.summary}</p>
      <TextList items={result.key_points} />
      {result.error && <p className="availability-error">{presentAssessmentError(result.error)}</p>}
      <details>
        <summary>
          Assumptions and missing evidence <span>+</span>
        </summary>
        <h4>Assumptions</h4>
        {result.assumptions.length ? (
          <TextList items={result.assumptions} />
        ) : (
          <p>Not provided.</p>
        )}
        <h4>Missing evidence</h4>
        {result.missing_data.length ? (
          <TextList items={result.missing_data} />
        ) : (
          <p>None listed.</p>
        )}
      </details>
      <div className="source-refs">
        Sources:{" "}
        {result.source_ids.length ? (
          result.source_ids.map((id) => (
            <a key={id} href="#sources">
              {id}
            </a>
          ))
        ) : (
          <span>Not provided</span>
        )}
      </div>
    </article>
  );
}

const outcomeTone = { SUPPORT: "positive", MODIFY: "mixed", REJECT: "negative", INSUFFICIENT_EVIDENCE: "unknown" } as const;
const shortOutcome = { SUPPORT: "Invest", MODIFY: "Caution", REJECT: "Don't invest", INSUFFICIENT_EVIDENCE: "Unclear" };

function SourceLinks({ ids, sources }: { ids: string[]; sources: Report["context"]["sources"] }) {
  if (!ids.length) return null;
  return (
    <div className="am-sources">
      <span className="rv-label">Sources</span>
      {ids.map((id) => {
        const src = sources.find((s) => s.id === id);
        const url = safeSourceUrl(src?.url);
        return url ? (
          <a key={id} href={url} target="_blank" rel="noopener noreferrer">{src?.title ?? id} ↗</a>
        ) : (
          <span key={id} className="am-nolink">{src?.title ?? id}</span>
        );
      })}
    </div>
  );
}

function ModelPanel({ out }: { out: ModelOutput | null }) {
  if (!out) return null;
  return (
    <div className="mo">
      <div className="mo-head">
        <code>{out.model}</code>
        <span className="mo-conf">confidence <strong>{out.confidence.toFixed(2)}</strong></span>
      </div>
      <table className="mo-table"><tbody>
        {out.metrics.map((m) => (
          <tr key={m.label}><th>{m.label}</th><td>{m.value}{m.note && <small> {m.note}</small>}</td></tr>
        ))}
      </tbody></table>
      <span className="rv-label">Feature importance</span>
      <div className="mo-feats">
        {out.features.map((f) => (
          <div key={f.name} className="mo-feat">
            <span>{f.name}</span>
            <div className="mo-bar"><div style={{ width: `${f.weight * 100}%` }} /></div>
            <code>{f.weight.toFixed(2)}</code>
          </div>
        ))}
      </div>
    </div>
  );
}

function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="ia-overlay" onClick={onClose}>
      <div className="ia-modal" role="dialog" aria-modal="true" aria-label={title} onClick={(e) => e.stopPropagation()}>
        <div className="ia-modal-head">
          <h2>{title}</h2>
          <button type="button" className="ia-close" aria-label="Close" onClick={onClose}>×</button>
        </div>
        <div className="ia-modal-body">{children}</div>
      </div>
    </div>
  );
}

function ReportView({ report }: { report: Report }) {
  const { budget_figures: budget, judge_review: judge, recommendation } = report;
  const [openRole, setOpenRole] = useState<Role | null>(null);
  const [details, setDetails] = useState(false);
  const score = assessmentScore(report);
  const analysis = budgetAnalysis(report);
  const tone = outcomeTone[recommendation.outcome];
  const cost = budget.estimated_cost, avail = budget.available_budget;
  const max = Math.max(cost ?? 0, avail ?? 0) || 1;
  const over = cost !== null && avail !== null && cost > avail;
  const gap = cost !== null && avail !== null ? Math.max(0, cost - avail) : null;
  const active = report.results.find((r) => r.role === openRole);
  return (
    <div className="report-content rv">
      <section className={`rv-verdict ${tone}`}>
        <div>
          <span className="rv-label">Verdict</span>
          <h2>{shortOutcome[recommendation.outcome]}</h2>
          <p>{recommendation.score_reason ?? recommendation.rationale[0] ?? outcomes[recommendation.outcome]}</p>
        </div>
        <div className="rv-score" aria-label="Overall score">
          <strong>{score ?? "—"}</strong><span>/ 100</span>
        </div>
      </section>

      <section className="rv-budget" aria-label="Budget vs cost">
        <div className="rv-budget-head">
          <span>Budget <strong>{money(avail, budget.currency)}</strong></span>
          <span>Estimated cost <strong className={over ? "bad" : ""}>{money(cost, budget.currency)}</strong></span>
        </div>
        <div className="rv-bar">
          {avail !== null && <div className="rv-bar-budget" style={{ width: `${(Math.min(avail, cost ?? avail) / max) * 100}%` }} />}
          {over && gap !== null && <div className="rv-bar-over" style={{ width: `${(gap / max) * 100}%` }} />}
        </div>
        <div className="ba-summary">
          <div><span>{over ? "Funding gap" : "Remaining budget"}</span><strong className={over ? "ba-negative" : "ba-positive"}>{money(over ? analysis.gap : analysis.remaining, budget.currency)}</strong></div>
          <div><span>Budget coverage</span><strong>{analysis.coverage === null ? "—" : `${analysis.coverage}%`}</strong></div>
        </div>
        {report.cost_estimate && <div className="ba-scenarios">
          {analysis.range.map((item) => <div key={item.label}><span>{item.label} estimate</span><strong>{money(item.cost, budget.currency)}</strong><small>{item.gap === null ? "Affordability unknown" : item.gap > 0 ? `${money(item.gap, budget.currency)} short` : `${money(item.remaining, budget.currency)} remaining`}</small></div>)}
        </div>}
      </section>

      {analysis.alternatives.length > 0 && <section className="ba-improvements" aria-label="Possible improvements">
        <h3>Possible improvements</h3>
        {analysis.alternatives.map((item, index) => <article className="ba-improvement" key={index}>
          <h4>{item.title}</h4><p>{item.rationale}</p>
          {item.saving !== null && <dl><div><dt>{item.saving >= 0 ? "Estimated saving" : "Additional cost"}</dt><dd>{money(Math.abs(item.saving), budget.currency)}</dd></div><div><dt>Revised total</dt><dd>{money(item.cost, budget.currency)}</dd></div><div><dt>{item.gap !== null && item.gap > 0 ? "Remaining gap" : "Remaining budget"}</dt><dd>{money(item.gap !== null && item.gap > 0 ? item.gap : item.remaining, budget.currency)}</dd></div></dl>}
          <p><strong>Trade-off:</strong> {item.tradeoff}</p><p className="ba-basis">{item.cost_basis}</p>
          <SourceLinks ids={item.source_ids} sources={report.context.sources} />
        </article>)}
        <p className="ba-basis">Independent alternatives; savings are not cumulative. Revised costs remain conditional estimates.</p>
      </section>}

      <section className="rv-chips">
        {roles.map((role) => {
          const r = report.results.find((x) => x.role === role);
          if (!r) return null;
          return (
            <button type="button" key={role} className="rv-chip" onClick={() => setOpenRole(role)}>
              <Icon name={roleIcons[role]} size={18} />
              <span>{roleLabels[role]}</span>
              <span className={`badge ${r.verdict}`}>{r.availability === "unavailable" ? "N/A" : verdicts[r.verdict]}</span>
            </button>
          );
        })}
      </section>

      <Button type="button" className="rv-details" onClick={() => setDetails(true)}>Details</Button>

      <Modal open={!!active} onClose={() => setOpenRole(null)} title={active ? roleLabels[active.role] : ""}>
        {active && (
          <div className="am">
            <div className="am-head">
              <span className="am-icon"><Icon name={roleIcons[active.role]} size={22} /></span>
              <span className={`badge ${active.verdict}`}>{active.availability === "unavailable" ? "Unavailable" : verdicts[active.verdict]}</span>
              {active.availability === "ok" && active.score !== undefined && active.score !== null && <strong>{active.score} / 100</strong>}
            </div>
            {active.availability === "ok" && active.score_reason && <p className="am-summary">{active.score_reason}</p>}
            <ModelPanel out={modelOutput(report, active.role)} />
            <p className="am-summary">{active.summary}</p>
            {active.error && <p className="availability-error">{presentAssessmentError(active.error)}</p>}
            {active.key_points.length > 0 && (
              <div className="am-points">{active.key_points.map((t, i) => <div key={i} className="am-point">{t}</div>)}</div>
            )}
            <div className="am-cols">
              <div><span className="rv-label">Assumptions</span>{active.assumptions.length ? <TextList items={active.assumptions} /> : <p className="am-empty">None</p>}</div>
              <div><span className="rv-label">Missing evidence</span>{active.missing_data.length ? <TextList items={active.missing_data} /> : <p className="am-empty">None</p>}</div>
            </div>
            <SourceLinks ids={active.source_ids} sources={report.context.sources} />
          </div>
        )}
      </Modal>

      <Modal open={details} onClose={() => setDetails(false)} title="Details">
        {report.cost_estimate && <>
          <span className="rv-label">Cost estimate</span>
          <p>{report.cost_estimate.basis}</p>
          <p>{money(report.cost_estimate.low, budget.currency)} – {money(report.cost_estimate.high, budget.currency)}</p>
          <table className="mo-table"><thead><tr><th>Item</th><th>Quantity</th><th>Unit cost</th><th>Total</th></tr></thead>
            <tbody>{report.cost_estimate.breakdown.map((line, index) => <tr key={index}><th>{line.label}</th><td>{line.quantity} {line.unit}</td><td>{money(line.unit_cost, budget.currency)}</td><td>{money(line.total, budget.currency)}</td></tr>)}</tbody>
          </table>
          <TextList items={report.cost_estimate.assumptions} />
          <TextList items={report.cost_estimate.missing_data} />
          <SourceLinks ids={report.cost_estimate.source_ids} sources={report.context.sources} />
        </>}
        <span className="rv-label">Model runs</span>
        <table className="mo-table">
          <thead><tr><th>Area</th><th>Verdict</th><th>Score / 100</th><th>Basis</th></tr></thead>
          <tbody>
            {report.results.map((r) => (
              <tr key={r.role}><th>{roleLabels[r.role]}</th><td>{verdicts[r.verdict]}</td><td>{r.availability === "ok" ? r.score ?? "—" : "—"}</td><td>{r.availability === "ok" ? r.score_reason ?? r.summary : "Unavailable"}</td></tr>
            ))}
          </tbody>
        </table>
        <span className="rv-label">Judge checks · {judge.status} · {outcomeLabels[judge.project_outcome]}</span>
        {judge.error && <p className="availability-error">{presentAssessmentError(judge.error)}</p>}
        {judge.issues.length ? (
          <table className="mo-table">
            <thead><tr><th>Area</th><th>Severity</th><th>Finding</th></tr></thead>
            <tbody>{judge.issues.map((i, k) => <tr key={k}><th>{i.role === "all" ? "All" : roleLabels[i.role]}</th><td className={i.severity}>{i.severity}</td><td>{i.message}</td></tr>)}</tbody>
          </table>
        ) : <p className="am-empty">No issues</p>}
        <span className="rv-label">Comparable projects</span>
        <table className="mo-table">
          <thead><tr><th>Project</th><th>Location</th><th>Amount</th><th>Δ vs proposal</th></tr></thead>
          <tbody>{report.context.similar_projects.map((c, k) => {
            const cost = budget.estimated_cost;
            const d = c.amount !== null && c.amount > 0 && cost !== null && c.amount_type === "total_cost" && c.currency === budget.currency ? (cost - c.amount) / c.amount : null;
            return <tr key={k}><th>{c.title}</th><td>{c.location}</td><td>{c.amount === null ? "—" : money(c.amount, c.currency ?? "EUR")}{c.amount_type === "grant" && <small> grant</small>}</td><td>{d === null ? "—" : `${d > 0 ? "+" : ""}${(d * 100).toFixed(0)}%`}</td></tr>;
          })}</tbody>
        </table>
        {recommendation.changes_or_next_steps.length > 0 && (<><span className="rv-label">Next steps</span><TextList items={recommendation.changes_or_next_steps} /></>)}
        <span className="rv-label">Run</span>
        <table className="mo-table"><tbody>
          <tr><th>Analysis rounds</th><td>{report.analysis_rounds} / 3</td></tr>
          <tr><th>Proposal</th><td>{report.proposal.description} · {report.proposal.location}</td></tr>
        </tbody></table>
        <ContextView context={report.context} />
      </Modal>
    </div>
  );
}

function ContextView({ context }: { context: PreparedContext }) {
  const sourcesCtx = context.sources;
  const groups: [string, ContextNote[]][] = [
    ["Demand", context.demand_notes],
    ["Location and environment", context.location_environment_notes],
    ["Costs", context.cost_notes],
    ["Funding", context.funding_notes],
  ];
  function contextNote(note: ContextNote, index: number) {
    return (
      <div className="context-note" key={index}>
        <span className={`badge source-kind ${note.kind}`}>
          {sourceLabels[note.kind]}
        </span>
        <p>{note.text}</p>
        <SourceLinks ids={note.source_ids} sources={sourcesCtx} />
      </div>
    );
  }
  return (
    <section id="sources" className="sources" aria-labelledby="sources-title">
      <span className="eyebrow">ASSESSMENT EVIDENCE</span>
      <h3 id="sources-title">Sources and evidence</h3>
      {contextNote(context.region_summary, 0)}
      <details className="context-details">
        <summary>
          Context and comparable projects <span>+</span>
        </summary>
        {groups.map(([title, entries]) => (
          <div key={title}>
            <h4>{title}</h4>
            {entries.length ? (
              entries.map(contextNote)
            ) : (
              <p>No evidence provided.</p>
            )}
          </div>
        ))}
        <h4>Comparable projects</h4>
        {context.similar_projects.length ? (
          context.similar_projects.map((project, index) => (
            <div className="comparable" key={index}>
              <h4>{project.title}</h4>
              <p>{project.location}</p>
              <p>
                <strong>
                  {project.amount_type === "total_cost"
                    ? "Total cost"
                    : project.amount_type === "grant"
                      ? "Grant amount"
                      : "Amount type unknown"}
                  :
                </strong>{" "}
                {project.amount === null
                  ? "Unknown"
                  : money(project.amount, project.currency ?? "EUR")}
              </p>
              {contextNote(project, index)}
            </div>
          ))
        ) : (
          <p>No comparable projects provided.</p>
        )}
      </details>
      {context.sources.length ? (
        context.sources.map((source) => {
          const url = safeSourceUrl(source.url);
          return (
            <div className="source-row" key={source.id}>
              <div>
                {url ? (
                  <a href={url} target="_blank" rel="noopener noreferrer">
                    {source.title} ↗
                  </a>
                ) : (
                  <span>{source.title}</span>
                )}
              </div>
            </div>
          );
        })
      ) : (
        <div className="notice">
          No source records provided. Analyst references cannot be verified from this report.
        </div>
      )}
    </section>
  );
}

export default function App() {
  const [mode, setMode] = useState<Mode>("saved_demo");
  const [scenario, setScenario] = useState<ScenarioId>("baseline");
  const [proposal, setProposal] = useState<Proposal>(
    () => getSavedReport("baseline").proposal,
  );
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [retryableError, setRetryableError] = useState(false);
  const active = useRef<AbortController | null>(null);
  const resultRef = useRef<HTMLElement>(null);
  useEffect(() => () => active.current?.abort(), []);

  function resetScenario(id: ScenarioId) {
    setScenario(id);
    setProposal(getSavedReport(id).proposal);
    setReport(null);
    setError("");
  }
  function changeMode(next: Mode) {
    setMode(next);
    setReport(null);
    setError("");
  }
  function edit<K extends keyof Proposal>(key: K, value: Proposal[K]) {
    setProposal((previous) => ({ ...previous, [key]: value }));
    setReport(null);
    setError("");
  }
  async function analyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const controller = new AbortController();
    active.current = controller;
    setLoading(true);
    setReport(null);
    setError("");
    let timedOut = false;
    const timeout = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, ASSESS_TIMEOUT_MS);
    try {
      const next = await requestAssessment(
        proposal,
        mode,
        scenario,
        controller.signal,
      );
      setReport(next);
      requestAnimationFrame(() =>
        resultRef.current?.focus({ preventScroll: true }),
      );
    } catch (cause) {
      setRetryableError(!(cause instanceof AssessmentServiceError) || cause.retryable);
      if (timedOut)
        setError(
          `Assessment timed out (${Math.ceil(ASSESS_TIMEOUT_MS / 1000)} s). Try again.`,
        );
      else if (!controller.signal.aborted)
        setError(
          cause instanceof Error
            ? presentAssessmentError(cause.message)
            : "Something went wrong. Try again.",
        );
    } finally {
      clearTimeout(timeout);
      active.current = null;
      setLoading(false);
    }
  }
  const editedSaved =
    mode === "saved_demo" && !matchesSavedProposal(proposal, scenario);
  return (
    <>
      <header className="site-header">
        <a className="brand" href="#">
          <span className="brand-mark">
            <span aria-hidden="true">ia</span>
          </span>
          <span>
            Invest <span className="brand-light">Advisor</span>
          </span>
        </a>
      </header>
      <main>
        <section className="hero">
          <div>
            <h1>
              Invest Advisor<span className="brand-dot">.</span>
            </h1>
          </div>
          <div className="region-stamp">
            <Icon name="pin" size={19} />
            <div>
              <strong>Prešov / Poloniny</strong>
              <span>REGIONAL CONTEXT</span>
            </div>
          </div>
        </section>
        <div className="workspace">
          <aside className="proposal-panel" aria-labelledby="proposal-title">
            <div className="panel-heading">
              <h2 id="proposal-title">Investment proposal</h2>

            </div>
            <form onSubmit={analyze}>
              <fieldset disabled={loading} className="form-fields">
                <legend className="sr-only">Proposal and assessment mode</legend>
                <div className="mode-control" aria-label="Assessment mode">
                  <Button
                    type="button"
                    aria-pressed={mode === "saved_demo"}
                    onClick={() => changeMode("saved_demo")}
                    className={mode === "saved_demo" ? "selected" : ""}
                  >
                    <Icon name="file" size={15} />
                    Saved
                  </Button>
                  <Button
                    type="button"
                    aria-pressed={mode === "live"}
                    onClick={() => changeMode("live")}
                    className={mode === "live" ? "selected" : ""}
                  >
                    <span className="live-dot" />
                    Live
                  </Button>
                </div>
                {mode === "saved_demo" && (
                  <label>
                    Scenario
                    <select
                      value={scenario}
                      onChange={(e) =>
                        resetScenario(e.target.value as ScenarioId)
                      }
                    >
                      {Object.entries(scenarios).map(([id, item]) => (
                        <option value={id} key={id}>
                          {item.label}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
                <div className="topic-choices" aria-label="Project topics">
                  <div className="topic-item"><img src={cottageImage} alt="" width={56} height={56} /><span>Cottages</span></div>
                  <div className="topic-item"><img src={parkingImage} alt="" width={56} height={56} /><span>Parking</span></div>
                  <div className="topic-item"><img src={towerImage} alt="" width={56} height={56} /><span>Lookout towers</span></div>
                </div>
                <label>
                  Project description
                  <textarea
                    required
                    rows={5}
                    maxLength={5000}
                    value={proposal.description}
                    onChange={(e) => edit("description", e.target.value)}
                  />
                </label>
                <label>
                  Location
                  <div className="input-with-icon">
                    <Icon name="pin" size={17} />
                    <input
                      required
                      maxLength={500}
                      value={proposal.location}
                      onChange={(e) => edit("location", e.target.value)}
                    />
                  </div>
                </label>
                <div className="amount-fields">
                  <label>
                    Available budget
                    <input
                      inputMode="decimal"
                      type="number"
                      min="0"
                      step="0.01"
                      placeholder="Unknown"
                      value={proposal.available_budget ?? ""}
                      onChange={(e) =>
                        edit(
                          "available_budget",
                          e.target.value === "" ? null : e.target.valueAsNumber,
                        )
                      }
                    />
                  </label>
                </div>
                <div className="currency-note">
                  <span>Currency: EUR (€)</span>
                  <span>Unknown amounts: leave blank</span>
                </div>
                {editedSaved && (
                  <div className="edited-note">
                    Saved inputs changed. Switch to Live or{" "}
                    <Button
                      type="button"
                      onClick={() => resetScenario(scenario)}
                    >
                      restore saved inputs
                    </Button>
                    .
                  </div>
                )}
                <Button type="submit" className="analyze-button">
                  {loading ? (
                    <>
                      <span className="button-spinner" />
                      {mode === "saved_demo"
                        ? "Opening report…"
                        : "Assessing proposal…"}
                    </>
                  ) : (
                    <>
                      {error && retryableError ? "Try again" : "Assess proposal"}
                      <Icon name="arrow" size={19} />
                    </>
                  )}
                </Button>
              </fieldset>
              {loading && (
                <Button
                  className="text-button cancel-button"
                  type="button"
                  onClick={() => active.current?.abort()}
                >
                  Cancel
                </Button>
              )}
              {error && (
                <div className="error-message" role="alert">
                  <Icon name="alert" size={19} />
                  <div>
                    <strong>Assessment failed.</strong>
                    <p>{error}</p>
                    <Button
                      className="text-button"
                      type="button"
                      onClick={() => {
                        changeMode("saved_demo");
                        resetScenario(scenario);
                      }}
                    >
                      Restore saved
                    </Button>
                  </div>
                </div>
              )}
            </form>
          </aside>
          <section
            className="results-panel"
            ref={resultRef}
            tabIndex={-1}
            aria-label="Assessment report"
            aria-busy={loading}
          >
            <div className="sr-only" role="status" aria-live="polite">
              {loading
                ? mode === "saved_demo"
                  ? "Opening saved report"
                  : "Assessment in progress"
                : report
                  ? `Report ready. ${outcomes[report.recommendation.outcome]}.`
                  : ""}
            </div>
            {report && <ReportView report={report} />}
          </section>
        </div>
      </main>
    </>
  );
}
