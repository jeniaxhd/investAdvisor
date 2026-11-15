import { getSavedComparison, scenarios } from "./opportunity-fixtures.ts";
import type { ScenarioId } from "./opportunity-fixtures.ts";
import type { CandidateId, OpportunityReport } from "./types.ts";

// Compare the full snapshot, including scores and evidence. Never reuse a saved
// PDF merely because a location or candidate happens to have the same name.
function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.entries(value).sort(([a], [b]) => a.localeCompare(b))
      .map(([key, v]) => `${JSON.stringify(key)}:${canonical(v)}`).join(",")}}`;
  }
  return JSON.stringify(value);
}
export function savedPdfPath(report: OpportunityReport, candidate: CandidateId): string | null {
  if (report.mode !== "saved_demo") return null;
  const serialized = canonical(report);
  for (const id of Object.keys(scenarios) as ScenarioId[]) {
    if (canonical(getSavedComparison(id)) === serialized) return `/reports/${id}/${candidate}.pdf`;
  }
  return null;
}
export async function fetchReportPdf(report: OpportunityReport, candidate: CandidateId): Promise<Blob> {
  const path = savedPdfPath(report, candidate);
  const base = (import.meta.env?.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
  let response: Response;
  try {
    response = path ? await fetch(`${import.meta.env?.BASE_URL ?? "/"}${path.slice(1)}`, { signal: AbortSignal.timeout(30000) }) :
      await fetch(`${base}/reports/${candidate}.pdf`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(report), signal: AbortSignal.timeout(60000),
      });
  } catch {
    throw new Error("PDF nie je dostupné. Overte pripojenie alebo spustenie backendu a skúste znova.");
  }
  if (!response.ok || !response.headers.get("content-type")?.includes("application/pdf")) {
    throw new Error(`PDF sa nepodarilo pripraviť (HTTP ${response.status}). Skúste znova.`);
  }
  const blob = await response.blob();
  if (await blob.slice(0, 5).text() !== "%PDF-") throw new Error("Služba nevrátila platný súbor PDF.");
  return blob;
}
export async function downloadReportPdf(report: OpportunityReport, candidate: CandidateId) {
  const blob = await fetchReportPdf(report, candidate);
  const names = { cottage: "chata", parking: "parkovisko", toilets: "hygienicke-zazemie" };
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url; anchor.download = `investadvisor-${names[candidate]}.pdf`;
  document.body.appendChild(anchor); anchor.click(); anchor.remove();
  // Leave enough time for browsers to start reading the download.
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
