import { useState } from "react";
import { Button } from "./Button.tsx";
import { downloadReportPdf } from "../lib/pdf.ts";
import type { CandidateId, OpportunityReport } from "../lib/types.ts";

export function PdfDownload({ report, candidateId, title }: {
  report: OpportunityReport; candidateId: CandidateId; title: string;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  async function download() {
    setPending(true);
    setError("");
    try { await downloadReportPdf(report, candidateId); }
    catch (cause) {
      setError(cause instanceof Error ? cause.message : "PDF sa nepodarilo pripraviť.");
    } finally { setPending(false); }
  }
  return <div className="pdf-export">
    <Button type="button" className="pdf-button" disabled={pending}
      aria-label={`Stiahnuť report PDF: ${title}`} onClick={download}>
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
        <path d="M14 3H5v18h14V8l-5-5ZM14 3v6h5M8 13h8m-8 4h5" />
      </svg>
      {pending ? "Pripravujeme PDF…" : "Stiahnuť podrobný report PDF"}
      <span aria-hidden="true">↓</span>
    </Button>
    <small>Rozpočet · lokalita · 4 analýzy · skóre · riziká · zdroje</small>
    {error && <p role="alert" className="pdf-error">{error}</p>}
  </div>;
}
