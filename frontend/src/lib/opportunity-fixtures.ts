import realJson from "../../../examples/opportunities.json" with {type:"json"};
import acceptedJson from "../../../examples/opportunities-accepted.json" with {type:"json"};
import type { OpportunityReport } from "./types.ts";
export const scenarios = {
  real_context: {label:"Dostupné historické podklady", report:realJson as OpportunityReport},
  hypothetical: {label:"Doplnené podmienky · hypotetický scenár", report:acceptedJson as OpportunityReport},
};
export type ScenarioId = keyof typeof scenarios;
export function getSavedComparison(id:ScenarioId):OpportunityReport {return structuredClone(scenarios[id].report);}
