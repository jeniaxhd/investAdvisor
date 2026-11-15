import assert from "node:assert/strict";
import {test} from "node:test";
import {getSavedComparison} from "./opportunity-fixtures.ts";
import {parseOpportunities} from "./opportunities.ts";
import {fetchReportPdf,savedPdfPath} from "./pdf.ts";

test("presentation selects cottage and every exact saved snapshot has offline PDFs",()=>{
  for(const id of ["cottage_demo","real_context","hypothetical"] as const){
    const report=parseOpportunities(getSavedComparison(id));
    for(const candidate of report.candidates) assert.equal(savedPdfPath(report,candidate.id),`/reports/${id}/${candidate.id}.pdf`);
  }
  assert.equal(parseOpportunities(getSavedComparison("cottage_demo")).recommended_candidate_id,"cottage");
});
test("changed scores/evidence and live reports cannot reuse static demo PDF",()=>{
  const report=getSavedComparison("cottage_demo");report.candidates[0].report.results[0].summary+=" zmena";
  assert.equal(savedPdfPath(report,"cottage"),null);
  const live=getSavedComparison("cottage_demo");live.mode="live";
  assert.equal(savedPdfPath(live,"cottage"),null);
});
test("saved PDF download works without backend; live sends full snapshot",async t=>{
  const report=getSavedComparison("cottage_demo");
  t.mock.method(globalThis,"fetch",async(url:RequestInfo|URL,opts?:RequestInit)=>{
    if(report.mode==="saved_demo"){assert.equal(url,"/reports/cottage_demo/cottage.pdf");assert.equal(opts?.method,undefined);}
    else {assert.equal(url,"/reports/cottage.pdf");assert.equal(opts?.method,"POST");assert.deepEqual(JSON.parse(opts?.body as string),report);}
    return new Response("%PDF-1.7 test",{headers:{"content-type":"application/pdf"}});
  });
  assert.ok((await fetchReportPdf(report,"cottage")).size);
  report.mode="live";assert.ok((await fetchReportPdf(report,"cottage")).size);
});
test("HTML fallback and mislabeled PDF produce readable failures",async t=>{
  const report=getSavedComparison("cottage_demo");
  t.mock.method(globalThis,"fetch",async()=>new Response("<html>app</html>",{headers:{"content-type":"text/html"}}));
  await assert.rejects(fetchReportPdf(report,"cottage"),/PDF sa nepodarilo/);
  t.mock.method(globalThis,"fetch",async()=>new Response("not PDF",{headers:{"content-type":"application/pdf"}}));
  await assert.rejects(fetchReportPdf(report,"cottage"),/platný súbor PDF/);
});
