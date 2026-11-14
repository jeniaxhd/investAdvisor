import type { CandidateReport, Mode, OpportunityReport, OpportunityRequest } from "./types.ts";
import { getSavedComparison } from "./opportunity-fixtures.ts";
import type { ScenarioId } from "./opportunity-fixtures.ts";
import { parseReport } from "./report.ts";
const object = (v:unknown):v is Record<string,unknown> => !!v && typeof v==="object" && !Array.isArray(v);
const strings = (v:unknown):v is string[] => Array.isArray(v) && v.every(x=>typeof x==="string" && x.trim());
export function validateOpportunityRequest(v:unknown):v is OpportunityRequest {
  return object(v) && typeof v.location==="string" && !!v.location.trim() && typeof v.description==="string" && !!v.description.trim() &&
    (v.available_budget===null || typeof v.available_budget==="number" && Number.isFinite(v.available_budget) && v.available_budget>=0) &&
    v.currency==="EUR" && strings(v.goals);
}
export function parseOpportunities(v:unknown):OpportunityReport {
  const invalid=()=>new Error("Služba vrátila neúplné alebo neplatné porovnanie možností.");
  if (!object(v) || !validateOpportunityRequest(v.request) || !["live","saved_demo"].includes(v.mode as string) ||
      !Array.isArray(v.candidates) || v.candidates.length!==3 || !strings(v.rationale) || !v.rationale.length || !strings(v.limitations)) throw invalid();
  const candidates:CandidateReport[]=[]; const seen=new Set<string>();
  for (const c of v.candidates) {
    if (!object(c) || !["parking","cottage","toilets"].includes(c.id as string) || seen.has(c.id as string) ||
        typeof c.title!=="string" || typeof c.cost_basis!=="string") throw invalid();
    const report=parseReport(c.report);const p=report.proposal;
    if (p.location!==v.request.location || p.available_budget!==v.request.available_budget || p.currency!==v.request.currency ||
        JSON.stringify(p.goals)!==JSON.stringify(v.request.goals) || report.mode!==v.mode) throw invalid();
    seen.add(c.id as string); candidates.push({...c, report} as CandidateReport);
  }
  const order={parking:0,cottage:1,toilets:2};
  const accepted=candidates.filter(c=>c.report.scoring?.decision==="ACCEPTED")
    .sort((a,b)=>b.report.scoring!.average!-a.report.scoring!.average! || order[a.id]-order[b.id]);
  const selected=accepted[0]?.id ?? null;
  const decision=selected?"RECOMMENDED":candidates.some(c=>c.report.scoring?.decision==="INSUFFICIENT_EVIDENCE")?"INSUFFICIENT_EVIDENCE":"NO_RECOMMENDATION";
  if (v.recommended_candidate_id!==selected || v.decision!==decision) throw invalid();
  return {...v,candidates} as OpportunityReport;
}
export function matchesSavedRequest(request:OpportunityRequest,id:ScenarioId) {
  const expected=getSavedComparison(id).request;
  return (["location","description","available_budget","currency","goals"] as const).every(key=>JSON.stringify(request[key])===JSON.stringify(expected[key]));
}
export async function requestOpportunities(request:OpportunityRequest,mode:Mode,scenario:ScenarioId,signal:AbortSignal) {
  if (!validateOpportunityRequest(request)) throw new Error("Vyplňte miesto, cieľ a dostupný rozpočet v EUR, alebo nechajte sumu neznámu.");
  if (signal.aborted) throw new DOMException("Aborted","AbortError");
  if (mode==="saved_demo") {
    if (!matchesSavedRequest(request,scenario)) throw new Error("Uložené porovnanie patrí k pôvodným vstupom. Obnovte ich alebo použite režim Naživo.");
    return parseOpportunities(getSavedComparison(scenario));
  }
  const base=(import.meta.env?.VITE_API_BASE_URL??"").replace(/\/$/,"");
  let response:Response;
  try {response=await fetch(`${base}/recommend`,{method:"POST",headers:{"Content-Type":"application/json","Accept-Language":"sk-SK"},body:JSON.stringify(request),signal});}
  catch(error) {if(signal.aborted)throw error;throw new Error("Služba porovnania nie je dostupná. Overte backend alebo použite uložené demo.");}
  if (!response.ok) {
    let detail:unknown;try {detail=(await response.json()).detail;} catch { /* readable HTTP fallback */ }
    throw new Error(`${typeof detail==="string"?detail:"Porovnanie sa nepodarilo."} (HTTP ${response.status})`);
  }
  return parseOpportunities(await response.json());
}
