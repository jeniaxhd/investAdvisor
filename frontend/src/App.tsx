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
  demand: "Dopyt",
  location: "Lokalita",
  economics: "Ekonomika",
  budget: "Rozpočet",
};
const sourceLabels = {
  observed: "Pozorované",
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
  SUPPORT: "Podporiť realizáciu návrhu",
  MODIFY: "Pred rozhodnutím návrh upravte",
  REJECT: "V tejto podobe nepokračujte",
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

function ReportView({ report }: { report: Report }) {
  const {
    budget_figures: budget,
    judge_review: judge,
    recommendation,
  } = report;
  const unavailable = judge.availability === "unavailable";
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
      <p className="round-count">
        Dokončené kolá analýzy: <strong>{report.analysis_rounds} / 3</strong> ·
        zobrazený je konečný výsledok
      </p>
      <p className="figures-note">
        Dodané vstupy · rozdiel zo vstupného reportu · neznáme sumy zostávajú
        neznáme
      </p>
      <div className="analyst-grid">
        {roles.map((role, index) => {
          const result = report.results.find((item) => item.role === role);
          return result ? <AnalystCard key={role} index={index} result={result} /> : null;
        })}
      </div>
      <section
        className={`judge-panel ${judge.status === "PASS" ? "passed" : ""}`}
        aria-labelledby="judge-title"
      >
        <div className="judge-heading">
          <span className="judge-symbol">
            <Icon name={judge.status === "PASS" ? "check" : "alert"} />
          </span>
          <div>
            <span className="eyebrow">NEZÁVISLÁ KONTROLA</span>
            <h3 id="judge-title">Kontrola Judge</h3>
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
        aria-labelledby="recommendation-title"
      >
        <div className="recommendation-top">
          <span className="eyebrow">ZÁVEREČNÉ ODPORÚČANIE</span>
          <span className="outcome-code">
            {outcomeLabels[recommendation.outcome]}
          </span>
        </div>
        <h2 id="recommendation-title">{outcomes[recommendation.outcome]}</h2>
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
      <ContextView context={report.context} />
    </div>
  );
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
        <h4>Porovnateľné projekty</h4>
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
                  : money(project.amount, project.currency ?? "EUR")}
              </p>
              {contextNote(project, index)}
            </div>
          ))
        ) : (
          <p>Porovnateľné projekty neboli dodané.</p>
        )}
      </details>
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
            : "Štyri analýzy, kontrola Judge a záverečné odporúčanie. Posúdenie môžete kedykoľvek zrušiť."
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
  const [scenario, setScenario] = useState<ScenarioId>("baseline");
  const [proposal, setProposal] = useState<Proposal>(
    () => getSavedReport("baseline").proposal,
  );
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const active = useRef<AbortController | null>(null);
  const resultRef = useRef<HTMLElement>(null);
  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = "https://fonts.googleapis.com/css2?family=Nunito+Sans:wght@400;450;500;550;600;650;700;750&display=swap";
    document.head.appendChild(link);
    return () => link.remove();
  }, []);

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
        <div className="header-right">
          <span className="header-tag">CESTOVNÝ RUCH · S ROZVAHOU</span>
          <span className="demo-pill">Ukážkové prostredie</span>
        </div>
      </header>
      <main>
        <section className="hero">
          <div>
            <div className="hero-kicker">
              <span /> MIESTNY POTENCIÁL. INFORMOVANÉ ROZHODNUTIA.
            </div>
            <h1>
              Invest Advisor<span className="brand-dot">.</span>
            </h1>
            <p>
              Prvý pohľad na váš ďalší projekt v cestovnom ruchu.
              <br className="desktop-break" /> Štyri pohľady, ich podklady a
              cesta k ďalšiemu kroku.
            </p>
          </div>
          <div className="region-stamp">
            <Icon name="pin" size={19} />
            <div>
              <strong>Prešov / Poloniny</strong>
              <span>JEDEN REGIÓN. PRVÝ KROK.</span>
            </div>
          </div>
        </section>
        <div className="workspace">
          <aside className="proposal-panel" aria-labelledby="proposal-title">
            <div className="panel-heading">
              <span className="eyebrow">01 / VÁŠ ZÁMER</span>
              <h2 id="proposal-title">Investičný návrh</h2>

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
                    ? "Syntetický príklad. Bez živého volania modelov."
                    : "Odošle váš návrh službe na posúdenie."}
                </p>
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
                <div className="topic-choices" aria-label="Témy projektu">
                  <div className="topic-item"><img src={cottageImage} alt="" width={56} height={56} /><span>Chaty</span></div>
                  <div className="topic-item"><img src={parkingImage} alt="" width={56} height={56} /><span>Parkoviská</span></div>
                  <div className="topic-item"><img src={towerImage} alt="" width={56} height={56} /><span>Vyhliadkové veže</span></div>
                </div>
                <label>
                  Čo by ste chceli vybudovať?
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
                <div className="amount-fields">
                  <label>
                    Odhad nákladov
                    <input
                      inputMode="decimal"
                      type="number"
                      min="0"
                      step="0.01"
                      placeholder="Neznáme"
                      value={proposal.estimated_cost ?? ""}
                      onChange={(e) =>
                        edit(
                          "estimated_cost",
                          e.target.value === "" ? null : e.target.valueAsNumber,
                        )
                      }
                    />
                  </label>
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
                  <span>Neznáme sumy nechajte prázdne</span>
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
                      {error ? "Skúsiť znova" : "Posúdiť návrh"}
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
                  ? `Report je pripravený. ${outcomes[report.recommendation.outcome]}. ${report.mode === "saved_demo" ? "Uložené demo." : "Živý výsledok."}`
                  : ""}
            </div>
            {report ? (
              <ReportView report={report} />
            ) : (
              <EmptyReport loading={loading} mode={mode} />
            )}
          </section>
        </div>
      </main>
      <footer className="site-footer">
        <span>
          Invest Advisor
        </span>
        <p>
          Pripravené podklady. Viditeľné predpoklady. Premyslené rozhodnutia.
        </p>
        <span>HACKATHONOVÉ DEMO · 2026</span>
      </footer>
    </>
  );
}
