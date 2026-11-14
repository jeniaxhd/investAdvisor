import type { Report, Role } from "./types";

// Presentation-only simulated model outputs, derived deterministically from report inputs.
export type Theme = "parking" | "cottages" | "tower";
export type Metric = { label: string; value: string; note?: string };
export type Feature = { name: string; weight: number };
export type ModelOutput = { model: string; confidence: number; metrics: Metric[]; features: Feature[] };

export function detectTheme(text: string): Theme {
  const t = text.toLowerCase();
  if (/cottage|chat|house|chalet|hut|lodg/.test(t)) return "cottages";
  if (/tower|lookout|veža|vyhliad/.test(t)) return "tower";
  return "parking";
}

const priors = {
  parking: { unitCost: 2500, unit: "spaces", yearlyUses: (u: number) => u * 365 * 0.45 * 0.6, fee: 5, opexRate: 0.04, access: 0.78, permit: 0.35 },
  cottages: { unitCost: 45000, unit: "units", yearlyUses: (u: number) => u * 365 * 0.42, fee: 85, opexRate: 0.06, access: 0.64, permit: 0.55 },
  tower: { unitCost: 0, unit: "", yearlyUses: () => 18000, fee: 3, opexRate: 0.03, access: 0.71, permit: 0.45 },
} as const;

const eur = (n: number) => `€${Math.round(n).toLocaleString("en-GB")}`;
const pct = (n: number) => `${(n * 100).toFixed(1)}%`;

export function npv(rate: number, capex: number, cash: number, years = 15) {
  let v = -capex;
  for (let y = 1; y <= years; y++) v += cash / (1 + rate) ** y;
  return v;
}
export function irr(capex: number, cash: number, years = 15) {
  if (cash <= 0 || npv(0, capex, cash, years) < 0) return null;
  let lo = 0, hi = 1;
  for (let i = 0; i < 60; i++) { const m = (lo + hi) / 2; npv(m, capex, cash, years) > 0 ? (lo = m) : (hi = m); }
  return lo;
}

export function economics(capex: number, theme: Theme) {
  const p = priors[theme];
  const units = p.unitCost ? Math.max(1, Math.round(capex / p.unitCost)) : 1;
  const uses = p.yearlyUses(units);
  const revenue = uses * p.fee;
  const opex = capex * p.opexRate + revenue * 0.15;
  const cash = revenue - opex;
  return { units, uses, revenue, opex, cash, payback: cash > 0 ? capex / cash : null, npv: npv(0.06, capex, cash), irr: irr(capex, cash), breakEven: Math.min(1, opex / Math.max(revenue, 1)) };
}

function confidence(missing: number, verdict: string) {
  return Math.max(0.2, Math.min(0.92, 0.86 - missing * 0.11 - (verdict === "unknown" ? 0.18 : 0)));
}

export function modelOutput(report: Report, role: Role): ModelOutput | null {
  // Historical presentation fixtures are not outputs of a live ML engine.
  if (report.mode === "live") return null;
  const r = report.results.find((x) => x.role === role);
  const theme = detectTheme(report.proposal.description);
  const p = priors[theme];
  const capex = report.budget_figures.estimated_cost ?? 0;
  const budget = report.budget_figures.available_budget ?? 0;
  const e = economics(capex, theme);
  const conf = confidence(r?.missing_data.length ?? 3, r?.verdict ?? "unknown");
  if (role === "demand") {
    return { model: "demand-forecast · gbm v2.3", confidence: conf, metrics: [
      { label: "Annual uses P10 / P50 / P90", value: `${Math.round(e.uses * 0.65).toLocaleString("en-GB")} / ${Math.round(e.uses).toLocaleString("en-GB")} / ${Math.round(e.uses * 1.3).toLocaleString("en-GB")}` },
      { label: "Peak-season share (Jun–Sep)", value: "62%" },
      { label: "Seasonality index", value: "2.8×", note: "peak month vs mean" },
      { label: "Capacity", value: p.unit ? `${e.units} ${p.unit}` : "single structure" },
    ], features: [{ name: "Trail traffic (region)", weight: 0.34 }, { name: "Season length", weight: 0.27 }, { name: "Distance to settlement", weight: 0.21 }, { name: "Comparable uptake", weight: 0.18 }] };
  }
  if (role === "location") {
    return { model: "site-suitability · gis-score v1.4", confidence: conf, metrics: [
      { label: "Accessibility index", value: p.access.toFixed(2), note: "0–1" },
      { label: "Protected-area overlap", value: "Yes", note: "Poloniny NP buffer" },
      { label: "Permit rejection risk", value: pct(p.permit) },
      { label: "Road access class", value: theme === "cottages" ? "III" : "II" },
    ], features: [{ name: "Protected-area rules", weight: 0.38 }, { name: "Road access", weight: 0.29 }, { name: "Terrain slope", weight: 0.19 }, { name: "Utility connection", weight: 0.14 }] };
  }
  if (role === "economics") {
    return { model: "cashflow-sim · monte-carlo 10k", confidence: conf, metrics: [
      { label: "Revenue P50 / year", value: eur(e.revenue) },
      { label: "Opex / year", value: eur(e.opex) },
      { label: "Net cash flow / year", value: eur(e.cash) },
      { label: "Payback", value: e.payback ? `${e.payback.toFixed(1)} yrs` : "never" },
      { label: "NPV (6%, 15 yrs)", value: eur(e.npv) },
      { label: "IRR", value: e.irr === null ? "< 0%" : pct(e.irr) },
      { label: "Break-even utilisation", value: pct(e.breakEven * 0.45) },
    ], features: [{ name: "Fee level", weight: 0.31 }, { name: "Utilisation", weight: 0.3 }, { name: "Capex", weight: 0.24 }, { name: "Opex rate", weight: 0.15 }] };
  }
  const coverage = capex ? budget / capex : 0;
  const withCont = capex * 1.1;
  return { model: "funding-gap · rules v1.1", confidence: conf, metrics: [
    { label: "Budget coverage", value: pct(coverage) },
    { label: "Gap (base)", value: eur(Math.max(0, capex - budget)) },
    { label: "Contingency 10%", value: eur(capex * 0.1) },
    { label: "Gap incl. contingency", value: eur(Math.max(0, withCont - budget)) },
    { label: "Grant probability (EU/SK schemes)", value: pct(theme === "tower" ? 0.58 : theme === "parking" ? 0.46 : 0.31) },
  ], features: [{ name: "Gap size", weight: 0.44 }, { name: "Grant eligibility", weight: 0.32 }, { name: "Co-financing share", weight: 0.24 }] };
}
