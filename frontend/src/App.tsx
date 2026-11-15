import { useEffect, useId, useRef, useState } from "react";
import { Button } from "./components/Button.tsx";
import { PdfDownload } from "./components/PdfDownload.tsx";
import cottageImage from "./assets/cottage.webp";
import parkingImage from "./assets/parking.webp";
import type { FormEvent, ReactNode } from "react";
import { getSavedComparison, scenarios } from "./lib/opportunity-fixtures.ts";
import type { ScenarioId } from "./lib/opportunity-fixtures.ts";
import { matchesSavedRequest, requestOpportunities } from "./lib/opportunities.ts";
import {
  ASSESS_TIMEOUT_MS,
  money,
  safeSourceUrl,
} from "./lib/report.ts";
import { roles } from "./lib/types.ts";
import { rubric, groupLabels, decisionLabels } from "./lib/scoring.ts";
import { budgetAnalysis } from "./lib/budget.ts";
import type {
  AnalystResult,
  Mode,
  OpportunityRequest,
  OpportunityReport,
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
  demand: "Dopyt",
  location: "Lokalita",
  economics: "Ekonomika",
  budget: "Rozpočet",
};
const sourceLabels = {
  observed: "Pozorované",
  assessment: "Posúdenie Judge",
  assumed: "Predpoklad",
  synthetic: "Syntetické",
};
const outcomeLabels = {
  SUPPORT: "Podporiť",
  MODIFY: "Upraviť",
  REJECT: "Zamietnuť",
  INSUFFICIENT_EVIDENCE: "Nedostatok podkladov",
};
const roleDescriptions: Record<Role, string> = {
  demand: "Návštevnosť a sezónnosť",
  location: "Prístup a životné prostredie",
  economics: "Náklady a súvislosti",
  budget: "Dostupnosť a financovanie",
};
const verdicts = {
  positive: "Priaznivé",
  mixed: "Zmiešané",
  negative: "Riziko",
  unknown: "Neznáme",
};
const outcomes = {
  SUPPORT: "Odporúčané na ďalšiu prípravu",
  MODIFY: "Pred rozhodnutím návrh upravte",
  REJECT: "Zámer sa v tejto podobe neodporúča",
  INSUFFICIENT_EVIDENCE: "Na rozhodnutie chýbajú podklady",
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
            ? "Nedostupné"
            : verdicts[result.verdict]}
        </span>
      </div>
      <p className="analyst-summary">{result.summary}</p>
      <TextList items={result.key_points} />
      {result.error && <p className="availability-error">{result.error}</p>}
      <details>
        <summary>
          Predpoklady a chýbajúce podklady <span>+</span>
        </summary>
        <h4>Predpoklady</h4>
        {result.assumptions.length ? (
          <TextList items={result.assumptions} />
        ) : (
          <p>Neuvedené.</p>
        )}
        <h4>Chýbajúce podklady</h4>
        {result.missing_data.length ? (
          <TextList items={result.missing_data} />
        ) : (
          <p>Žiadne uvedené.</p>
        )}
      </details>
      <div className="source-refs">
        Zdroje:{" "}
        {result.source_ids.length ? (
          result.source_ids.map((id) => (
            <a key={id} href="#sources">
              {id}
            </a>
          ))
        ) : (
          <span>Neuvedené</span>
        )}
      </div>
    </article>
  );
}

function ReportView({ report, showContext = true }: { report: Report; showContext?: boolean }) {
  const reportId = useId();
  const {
    budget_figures: budget,
    judge_review: judge,
    recommendation,
  } = report;
  const unavailable = judge.availability === "unavailable";
  const analysis = budgetAnalysis(report);
  return (
    <div className="report-content">
      <div className="report-title">
        <div>
          <span className="eyebrow">VÝSLEDOK POSÚDENIA</span>
          <h2>Štyri pohľady. Jasnejší obraz.</h2>
        </div>
        <span className={`mode-badge ${report.mode}`}>
          <span />
          {report.mode === "saved_demo" ? "Uložené demo" : "Živý výsledok"}
        </span>
      </div>
      {report.mode === "saved_demo" && (
        <div className="notice">
          <Icon name="file" size={18} />
          <p>
            <strong>Uložený príklad.</strong> Vopred pripravený report, nie nová
            odpoveď modelu. Vstupy aj závery sú pevne dané.
          </p>
        </div>
      )}
      <details className="report-proposal">
        <summary>
          Posudzovaný návrh <span>+</span>
        </summary>
        <p>
          <strong>{report.proposal.location}</strong>
        </p>
        <p>{report.proposal.description}</p>
      </details>
      <div className="budget-strip" aria-label="Dodaný prehľad financovania">
        <div>
          <span>Odhad nákladov</span>
          <strong>{money(budget.estimated_cost, budget.currency)}</strong>
        </div>
        <div>
          <span>Dostupný rozpočet</span>
          <strong>{money(budget.available_budget, budget.currency)}</strong>
        </div>
        <div className="gap">
          <span>Chýbajúce financie</span>
          <strong>{money(budget.budget_gap, budget.currency)}</strong>
        </div>
      </div>
      <div className="ba-summary">
        <div><span>Zostávajúci rozpočet</span><strong>{money(analysis.remaining, budget.currency)}</strong></div>
        <div><span>Pokrytie nákladov rozpočtom</span><strong>{analysis.coverage === null ? "—" : `${analysis.coverage}%`}</strong></div>
      </div>
      {report.cost_estimate && <section className="ba-scenarios" aria-label="Rozsah odhadu nákladov">
        {analysis.range.map((item, index) => <div key={item.label}><span>{["Nízky odhad", "Základný odhad", "Vysoký odhad"][index]}</span><strong>{money(item.cost, budget.currency)}</strong><small>Chýbajúce financie: {money(item.gap, budget.currency)}</small></div>)}
      </section>}
      {analysis.alternatives.length > 0 && <section className="ba-improvements" aria-label="Možné zlepšenia">
        <h3>Možné zlepšenia</h3>
        {analysis.alternatives.map((item, index) => <article className="ba-improvement" key={index}>
          <h4>{item.title}</h4><p>{item.rationale}</p>
          {item.saving !== null && <p>Upravený odhad: {money(item.cost, budget.currency)} · medzera: {money(item.gap, budget.currency)}</p>}
          <p><strong>Dôsledky:</strong> {item.tradeoff}</p><p className="ba-basis">{item.cost_basis}</p>
          {!!item.source_ids.length && <p>Zdroje: {item.source_ids.join(", ")}</p>}
        </article>)}
        <p className="ba-basis">Samostatné alternatívy; úspory sa nesčítavajú. Upravené náklady zostávajú podmienenými odhadmi.</p>
      </section>}
      <Scorecard report={report} />
      <p className="round-count">
        Jedno kolo analýzy · pri nízkom skóre sa hodnotenie ukončí
      </p>
      <p className="figures-note">
        Dodané vstupy · rozdiel zo vstupného reportu · neznáme sumy zostávajú
        neznáme
      </p>
      <div className="analyst-grid">
        {roles.map((role, index) => (
          <AnalystCard
            key={role}
            index={index}
            result={report.results.find((result) => result.role === role)!}
          />
        ))}
      </div>
      <section
        className={`judge-panel ${judge.status === "PASS" ? "passed" : ""}`}
        aria-labelledby={`${reportId}-judge`}
      >
        <div className="judge-heading">
          <span className="judge-symbol">
            <Icon name={judge.status === "PASS" ? "check" : "alert"} />
          </span>
          <div>
            <span className="eyebrow">NEZÁVISLÁ KONTROLA</span>
            <h3 id={`${reportId}-judge`}>Kontrola Judge</h3>
          </div>
          <span
            className={`badge ${judge.status === "PASS" ? "positive" : "mixed"}`}
          >
            {unavailable
              ? "Nedostupná"
              : judge.status === "PASS"
                ? "Bez výhrad"
                : judge.status === "WARN"
                  ? "Vyžaduje pozornosť"
                  : "Nedostatok podkladov"}
          </span>
        </div>
        <p>{judge.summary}</p>
        {judge.blockers.length > 0 && <><h4>Kritické prekážky</h4><TextList items={judge.blockers} /></>}
        {judge.error && <p className="availability-error">{judge.error}</p>}
        <p>
          <strong>Posúdenie projektu:</strong>{" "}
          {outcomeLabels[judge.project_outcome]}
        </p>
        {judge.issues.map((issue, index) => (
          <div className="judge-issue" key={index}>
            <strong>
              {issue.role === "all" ? "Všetky oblasti" : roleLabels[issue.role]}{" "}
              <span>
                ·{" "}
                {issue.severity === "warning"
                  ? "upozornenie"
                  : issue.severity === "error"
                    ? "chyba"
                    : issue.severity}
              </span>
            </strong>
            <p>{issue.message}</p>
          </div>
        ))}
        {judge.limitations.length > 0 && (
          <div className="review-limits">
            <TextList items={judge.limitations} />
          </div>
        )}
      </section>
      <section
        className={`recommendation ${recommendation.outcome.toLowerCase()}`}
        aria-labelledby={`${reportId}-recommendation`}
      >
        <div className="recommendation-top">
          <span className="eyebrow">ZÁVEREČNÉ ODPORÚČANIE</span>
          <span className="outcome-code">
            {outcomeLabels[recommendation.outcome]}
          </span>
        </div>
        <h2 id={`${reportId}-recommendation`}>{outcomes[recommendation.outcome]}</h2>
        <TextList items={recommendation.rationale} />
        {recommendation.changes_or_next_steps.length > 0 && (
          <>
            <h4>Ďalšie kroky</h4>
            <ol className="next-steps">
              {recommendation.changes_or_next_steps.map((step, i) => (
                <li key={i}>
                  <span>{String(i + 1).padStart(2, "0")}</span>
                  {step}
                </li>
              ))}
            </ol>
          </>
        )}
        {recommendation.limitations.length > 0 && (
          <div className="recommendation-limits">
            <h4>Na čo nezabudnúť</h4>
            <TextList items={recommendation.limitations} />
          </div>
        )}
      </section>
      {showContext && <ContextView context={report.context} />}
    </div>
  );
}

function ComparisonView({ report }: { report: OpportunityReport }) {
  const selected = report.candidates.find(c => c.id === report.recommended_candidate_id);
  return <div className="report-content">
    <div className="report-title"><div><span className="eyebrow">ODPORÚČANIE PRE MIESTO</span>
      <h2>{selected ? selected.title : report.decision === "INSUFFICIENT_EVIDENCE" ? "Na odporúčanie chýbajú podklady" : "Zatiaľ bez odporúčanej investície"}</h2></div>
      <span className={`mode-badge ${report.mode}`}>{report.mode === "saved_demo" ? "Uložené demo" : "Živý výsledok"}</span></div>
    {report.mode === "saved_demo" && <div className="notice"><p>Vopred pripravené porovnanie. Analýzy a skóre sú syntetické; historické podklady sú označené samostatne.</p></div>}
    <p><strong>{report.request.location}</strong> · dostupný rozpočet {money(report.request.available_budget,report.request.currency)}</p>
    <TextList items={report.rationale} />
    <p>Posudzujeme tri pripravené demo možnosti. Systém odporúča variant s najvyšším priemerom zo spôsobilých možností; každá musí splniť hranicu 7,00/10 a nemať kritickú prekážku.</p>
    <div className="candidate-list">{report.candidates.map(candidate => {
      const {report: detail} = candidate;const score=detail.scoring!;
      const chosen = candidate.id === report.recommended_candidate_id;
      return <article className={`candidate-option ${chosen ? "chosen" : ""}`} key={candidate.id}>
        <div className="scorecard-header"><div><span className="eyebrow">{chosen ? "ODPORÚČANÁ MOŽNOSŤ" : "POSUDZOVANÁ MOŽNOSŤ"}</span>
          <h3 className="candidate-title">{candidate.id !== "toilets" && <img src={candidate.id === "cottage" ? cottageImage : parkingImage} alt="" width={48} height={48} />}{candidate.title}</h3></div><strong className="total-score">{score.average?.toFixed(2) ?? "—"}<small> / 10</small></strong></div>
        <p><strong>{decisionLabels[score.decision]}</strong></p>
        <p>Modelový odhad: {money(detail.proposal.estimated_cost, detail.proposal.currency)} · medzera {money(detail.budget_figures.budget_gap,detail.proposal.currency)}</p>
        <p className="figures-note">{candidate.cost_basis}</p>
        <TextList items={detail.recommendation.rationale} />
        <PdfDownload report={report} candidateId={candidate.id} title={candidate.title} />
        <details><summary>20 kritérií, analýzy a ďalšie kroky <span>+</span></summary><ReportView report={detail} showContext={false} /></details>
      </article>;
    })}</div>
    <TextList items={report.limitations} />
    <ContextView context={report.candidates[0].report.context} />
  </div>;
}

function Scorecard({ report }: { report: Report }) {
  const titleId = useId();
  const scoring = report.scoring;
  if (!scoring) return null;
  return <section className={`scorecard ${scoring.decision.toLowerCase()}`} aria-labelledby={titleId}>
    <span className="eyebrow">BODOVÉ HODNOTENIE JUDGE</span>
    <div className="scorecard-header"><h2 id={titleId}>{decisionLabels[scoring.decision]}</h2>
      <strong className="total-score">{scoring.average?.toFixed(2) ?? "—"}<small> / 10</small></strong></div>
    <p>Hranica ≥ 7,00 · 20 rovnako vážených kritérií · vyššie skóre znamená lepšiu pripravenosť.</p>
    <TextList items={scoring.reasons} />
    <div className="group-scores">{Object.entries(scoring.group_averages).map(([group, average]) =>
      <div key={group}><span>{groupLabels[group]}</span><strong>{average.toFixed(2)}<small> / 10</small></strong>
        <meter min={1} max={10} value={average} aria-label={`${groupLabels[group]} ${average} z 10`} /></div>)}</div>
    <details><summary>Všetkých {scoring.criterion_count} kritérií a dôvody <span>+</span></summary>
      <div className="score-table-wrap"><table className="score-table"><thead><tr><th>Oblasť / kritérium</th><th>Skóre</th><th>Zdôvodnenie a podklady</th></tr></thead>
        <tbody>{rubric.map(criterion => {
          const score = report.judge_review.scores.find(s => s.criterion === criterion.id);
          if (!score) return null;
          return <tr key={criterion.id}><td><small>{groupLabels[criterion.group]}</small><strong>{criterion.label}</strong></td>
            <td className={score.score >= 7 ? "score-good" : "score-low"}>{score.score}/10</td>
            <td>{score.reasoning}<small>{score.evidence_kind === "unknown" ? "Neznáme podklady" : sourceLabels[score.evidence_kind]}{score.source_ids.length ? ` · ${score.source_ids.join(", ")}` : ""}</small></td></tr>;
        })}</tbody></table></div>
    </details>
    <p className="figures-note">Skóre je úsudok o pripravenosti. Neznáme údaje znižujú pripravenosť; nie sú dôkazom zákazu. Prijatie nepredstavuje povolenie stavby.</p>
  </section>;
}

function ContextView({ context }: { context: PreparedContext }) {
  const groups: [string, ContextNote[]][] = [
    ["Dopyt", context.demand_notes],
    ["Lokalita a životné prostredie", context.location_environment_notes],
    ["Náklady", context.cost_notes],
    ["Financovanie", context.funding_notes],
  ];
  function contextNote(note: ContextNote, index: number) {
    return (
      <div className="context-note" key={index}>
        <span className={`badge source-kind ${note.kind}`}>
          {sourceLabels[note.kind]}
        </span>
        <p>{note.text}</p>
        <small>Zdroje: {note.source_ids.join(", ") || "Neuvedené"}</small>
      </div>
    );
  }
  return (
    <section id="sources" className="sources" aria-labelledby="sources-title">
      <span className="eyebrow">PODKLADY PRE POSÚDENIE</span>
      <h3 id="sources-title">Zdroje a podklady</h3>
      <p>
        Historické príklady poskytujú kontext. Nedokazujú rast cestovného ruchu
        ani úspešnosť investície.
      </p>
      {contextNote(context.region_summary, 0)}
      {!!context.statistics?.length && <section className="statistics" aria-label="Historické štatistiky">
        <h4>Historické výsledky a kapacity</h4><p>Každá hodnota patrí uvedenému obdobiu a zariadeniu. Tržba nie je zisk; prenocovania nie sú obsadenosť.</p>
        <div className="score-table-wrap"><table className="score-table"><thead><tr><th>Zariadenie / ukazovateľ</th><th>Hodnota</th><th>Obdobie a kontext</th></tr></thead><tbody>
          {context.statistics.map((stat, index) => <tr key={index}><td><small>{stat.scope}</small><strong>{stat.label}</strong></td>
            <td>{stat.value.toLocaleString("sk-SK")} {stat.unit}</td><td>{stat.period}<small>{stat.text}</small><small>{stat.source_ids.join(", ")}</small></td></tr>)}
        </tbody></table></div>
      </section>}
      <details className="context-details">
        <summary>
          Kontext a porovnateľné projekty <span>+</span>
        </summary>
        {groups.map(([title, entries]) => (
          <div key={title}>
            <h4>{title}</h4>
            {entries.length ? (
              entries.map(contextNote)
            ) : (
              <p>Podklady neboli dodané.</p>
            )}
          </div>
        ))}
      </details>
        <h4>Podobné existujúce projekty a skúsenosti</h4>
        {context.similar_projects.length ? (
          context.similar_projects.map((project, index) => (
            <div className="comparable" key={index}>
              <h4>{project.title}</h4>
              <p>{project.location}</p>
              <p>
                <strong>
                  {project.amount_type === "total_cost"
                    ? "Celkové náklady"
                    : project.amount_type === "grant"
                      ? "Výška grantu"
                      : "Význam sumy neznámy"}
                  :
                </strong>{" "}
                {project.amount === null
                  ? "Neznáme"
                  : money(project.amount, project.currency!)}
              </p>
              {contextNote(project, index)}
            </div>
          ))
        ) : (
          <p>Porovnateľné projekty neboli dodané.</p>
        )}
      {context.sources.length ? (
        context.sources.map((source) => {
          const url = safeSourceUrl(source.url);
          return (
            <div className="source-row" key={source.id}>
              <span className="source-id">{source.id}</span>
              <div>
                {url ? (
                  <a href={url} target="_blank" rel="noopener noreferrer">
                    {source.title} ↗
                  </a>
                ) : (
                  <span>{source.title}</span>
                )}
                {!url && <small>Externý odkaz nebol dodaný</small>}
              </div>
            </div>
          );
        })
      ) : (
        <div className="notice">
          Záznamy zdrojov neboli dodané. Odkazy analytikov preto nemožno overiť
          z tohto reportu.
        </div>
      )}
    </section>
  );
}

function EmptyReport({ loading, mode }: { loading: boolean; mode: Mode }) {
  return (
    <section
      className={`empty-report ${loading ? "loading" : ""}`}
      aria-labelledby="empty-title"
    >
      <div className="contour" aria-hidden="true">
        <svg viewBox="0 0 500 250" fill="none">
          <path d="M-50 230Q80 0 210 90T540 20M-40 250Q85 25 210 110T550 40M-30 270Q90 50 210 130T560 60M-20 290Q95 75 210 150T570 80M-10 310Q100 100 210 170T580 100M0 330Q105 125 210 190T590 120M10 350Q110 150 210 210T600 140" />
        </svg>
      </div>
      <span className={`empty-icon ${loading ? "spinner" : ""}`}>
        {!loading && <Icon name="leaf" size={30} />}
      </span>
      <span className="eyebrow">VIAC SÚVISLOSTÍ. LEPŠIE ROZHODNUTIE.</span>
      <h2 id="empty-title">
        {loading ? (
          mode === "saved_demo" ? (
            "Otvárame uložený príklad…"
          ) : (
            "Spájame jednotlivé pohľady…"
          )
        ) : (
          <>
            Jasnejší pohľad,
            <br />
            skôr než investujete.
          </>
        )}
      </h2>
      <p>
        {loading
          ? mode === "saved_demo"
            ? "Načítava sa pripravený report. Žiadny model sa práve nevolá."
            : "Porovnávame tri možnosti: parkovisko, chatu a hygienické zázemie. Štyri analýzy, Judge a záverečné odporúčanie."
          : "Preskúmajte príležitosť, pomenujte neznáme a zistite, čo treba urobiť ďalej."}
      </p>
      <div className="perspective-list">
        {roles.map((role, index) => (
          <div key={role}>
            <span className="perspective-icon">
              <Icon name={roleIcons[role]} />
            </span>
            <div>
              <strong>{roleLabels[role]}</strong>
              <span>{roleDescriptions[role]}</span>
            </div>
            <span className="perspective-index">0{index + 1}</span>
          </div>
        ))}
      </div>
      <div className="empty-foot">
        <Icon name="check" size={16} />
        <span>Štyri pohľady → Kontrola Judge → Odporúčanie</span>
      </div>
    </section>
  );
}

export default function App() {
  const [mode, setMode] = useState<Mode>("saved_demo");
  const [scenario, setScenario] = useState<ScenarioId>("cottage_demo");
  const [proposal, setProposal] = useState<OpportunityRequest>(
    () => getSavedComparison("cottage_demo").request,
  );
  const [report, setReport] = useState<OpportunityReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const active = useRef<AbortController | null>(null);
  const resultRef = useRef<HTMLElement>(null);
  useEffect(() => () => active.current?.abort(), []);

  function resetScenario(id: ScenarioId) {
    setScenario(id);
    setProposal(getSavedComparison(id).request);
    setReport(null);
    setError("");
  }
  function changeMode(next: Mode) {
    setMode(next);
    if (next === "live" && scenario !== "real_context") {
      setScenario("real_context"); setProposal(getSavedComparison("real_context").request);
    }
    setReport(null);
    setError("");
  }
  function edit<K extends keyof OpportunityRequest>(key: K, value: OpportunityRequest[K]) {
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
      const next = await requestOpportunities(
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
      if (timedOut)
        setError(
          `Posúdenie prekročilo časový limit (${Math.ceil(ASSESS_TIMEOUT_MS / 1000)} s). Skúste to znova alebo použite uložené demo.`,
        );
      else if (!controller.signal.aborted)
        setError(
          cause instanceof Error
            ? cause.message
            : "Niečo sa nepodarilo. Skúste to znova.",
        );
    } finally {
      clearTimeout(timeout);
      active.current = null;
      setLoading(false);
    }
  }
  const editedSaved =
    mode === "saved_demo" && !matchesSavedRequest(proposal, scenario);
  return (
    <>
      <header className="site-header">
        <a className="brand" href="#">
          <span className="brand-mark" aria-hidden="true">ia</span>
          <span>Invest <span className="brand-light">Advisor</span></span>
        </a>
        <span className="demo-pill">Ukážkové prostredie</span>
      </header>
      <main>
        <section className="hero">
          <div><h1>Invest Advisor<span className="brand-dot">.</span></h1>
            <p>Zadajte miesto, cieľ a rozpočet. Porovnáme tri možnosti investície.</p></div>
          <div className="region-stamp"><Icon name="pin" size={19} />
            <div><strong>Prešov / Poloniny</strong><span>REGIONÁLNY KONTEXT</span></div>
          </div>
        </section>
        <div className="workspace">
          <aside className="proposal-panel" aria-labelledby="proposal-title">
            <div className="panel-heading">
              <span className="eyebrow">01 / VÁŠ ZÁMER</span>
              <h2 id="proposal-title">Nájsť vhodnú investíciu</h2>
              <p>Zadajte miesto, cieľ a rozpočet. Možnosti navrhne systém.</p>
            </div>
            <form onSubmit={analyze}>
              <fieldset disabled={loading} className="form-fields">
                <legend className="sr-only">Návrh a režim posúdenia</legend>
                <div className="mode-control" aria-label="Režim posúdenia">
                  <Button
                    type="button"
                    aria-pressed={mode === "saved_demo"}
                    onClick={() => changeMode("saved_demo")}
                    className={mode === "saved_demo" ? "selected" : ""}
                  >
                    <Icon name="file" size={15} />
                    Uložené demo
                  </Button>
                  <Button
                    type="button"
                    aria-pressed={mode === "live"}
                    onClick={() => changeMode("live")}
                    className={mode === "live" ? "selected" : ""}
                  >
                    <span className="live-dot" />
                    Naživo
                  </Button>
                </div>
                <p className="mode-help">
                  {mode === "saved_demo"
                    ? "Vopred pripravené analýzy a skóre. Podklady môžu obsahovať reálne historické údaje."
                    : "Odošle váš návrh službe na posúdenie."}
                </p>
                {mode === "live" && <Button type="button" className="text-button" onClick={() => resetScenario("real_context")}>Načítať príklad: Nová Sedlica</Button>}
                {mode === "saved_demo" && (
                  <label>
                    Uložený príklad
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
                <label>
                  Čo chcete v tomto mieste zlepšiť?
                  <textarea
                    required
                    rows={5}
                    maxLength={5000}
                    value={proposal.description}
                    onChange={(e) => edit("description", e.target.value)}
                  />
                </label>
                <label>
                  Lokalita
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
                <div className="budget-field">
                  <label>
                    Dostupný rozpočet
                    <input
                      inputMode="decimal"
                      type="number"
                      min="0"
                      step="0.01"
                      placeholder="Neznáme"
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
                  <span>Mena: EUR (€)</span>
                  <span>Neznámy rozpočet nechajte prázdny</span>
                </div>
                {editedSaved && (
                  <div className="edited-note">
                    Upravili ste vstupy uloženého príkladu. Pre nové posúdenie
                    použite režim Naživo alebo{" "}
                    <Button
                      type="button"
                      onClick={() => resetScenario(scenario)}
                    >
                      obnovte uložené vstupy
                    </Button>
                    .
                  </div>
                )}
                <Button type="submit" className="analyze-button">
                  {loading ? (
                    <>
                      <span className="button-spinner" />
                      {mode === "saved_demo"
                        ? "Otvárame report…"
                        : "Posudzujeme návrh…"}
                    </>
                  ) : (
                    <>
                      {error ? "Skúsiť znova" : "Nájsť odporúčanie"}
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
                  Zrušiť
                </Button>
              )}
              {error && (
                <div className="error-message" role="alert">
                  <Icon name="alert" size={19} />
                  <div>
                    <strong>Posúdenie sa nepodarilo.</strong>
                    <p>{error}</p>
                    <Button
                      className="text-button"
                      type="button"
                      onClick={() => {
                        changeMode("saved_demo");
                        resetScenario(scenario);
                      }}
                    >
                      Obnoviť uložené demo
                    </Button>
                  </div>
                </div>
              )}
            </form>
            <div className="proposal-foot">
              <Icon name="leaf" size={17} />
              <p>
                Prvé posúdenie, nie schválenie.
                <br />
                Neznáme zostávajú viditeľné.
              </p>
            </div>
          </aside>
          <section
            className="results-panel"
            ref={resultRef}
            tabIndex={-1}
            aria-label="Report posúdenia"
            aria-busy={loading}
          >
            <div className="sr-only" role="status" aria-live="polite">
              {loading
                ? mode === "saved_demo"
                  ? "Otvárame uložený report"
                  : "Prebieha posúdenie"
                : report
                  ? `Report je pripravený. ${report.decision === "RECOMMENDED" ? "Odporúčanie je pripravené" : "Zatiaľ bez odporúčanej investície"}. ${report.mode === "saved_demo" ? "Uložené demo." : "Živý výsledok."}`
                  : ""}
            </div>
            {report ? (
              <ComparisonView report={report} />
            ) : (
              <EmptyReport loading={loading} mode={mode} />
            )}
          </section>
        </div>
      </main>
      <footer className="site-footer">
        <span>
          investadvisor<span className="brand-dot">.</span>
        </span>
        <p>
          Pripravené podklady. Viditeľné predpoklady. Premyslené rozhodnutia.
        </p>
        <span>HACKATHONOVÉ DEMO · 2026</span>
      </footer>
    </>
  );
}
