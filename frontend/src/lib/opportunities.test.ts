import assert from "node:assert/strict";
import {test} from "node:test";
import {getSavedComparison} from "./opportunity-fixtures.ts";
import {parseOpportunities,requestOpportunities} from "./opportunities.ts";

test("user supplies place, goal and budget; three projects are returned as candidates",()=>{
  const report=parseOpportunities(getSavedComparison("real_context"));
  assert.deepEqual(Object.keys(report.request).sort(),["available_budget","currency","description","goals","location"]);
  assert.deepEqual(report.candidates.map(c=>c.id),["parking","cottage","toilets"]);
  assert.equal(report.decision,"NO_RECOMMENDATION");assert.equal(report.recommended_candidate_id,null);
  const accepted=parseOpportunities(getSavedComparison("hypothetical"));
  assert.equal(accepted.recommended_candidate_id,"toilets");
});
test("missing, duplicated or fabricated candidates and selected IDs are rejected",()=>{
  for (const mutation of [
    (r:ReturnType<typeof getSavedComparison>)=>{r.recommended_candidate_id="cottage";},
    (r:ReturnType<typeof getSavedComparison>)=>{r.candidates[0]=r.candidates[1];},
    (r:ReturnType<typeof getSavedComparison>)=>{r.candidates.pop();},
    (r:ReturnType<typeof getSavedComparison>)=>{r.candidates[0].report.proposal.available_budget=1;},
  ]) {const report=getSavedComparison("hypothetical");mutation(report);assert.throws(()=>parseOpportunities(report));}
});
test("live input contains no facility or estimated-cost field and uses recommendation endpoint",async t=>{
  const report=getSavedComparison("real_context");
  t.mock.method(globalThis,"fetch",async(url:RequestInfo|URL,options?:RequestInit)=>{
    assert.equal(url,"/recommend");const body=JSON.parse(options!.body as string);
    assert.deepEqual(body,report.request);assert.equal("estimated_cost" in body,false);assert.equal("candidate_id" in body,false);
    return new Response(JSON.stringify(report),{status:200});
  });
  assert.equal((await requestOpportunities(report.request,"live","real_context",new AbortController().signal)).decision,"NO_RECOMMENDATION");
});
