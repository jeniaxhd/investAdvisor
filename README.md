# InvestAdvisor — small hackathon demo

Updated: 14 November 2026. This is the agreed **demo-only plan**, not a claim that the application is implemented.

A municipality enters a tourism-investment idea and sees four short analyses and one recommendation. Demonstrate one prepared Prešov/Poloniny trailhead-parking example first.

## Five plain model calls

**All four analysts are tool-free LLM calls.** The final recommendation is also a tool-free call. No model receives tool/function definitions, web search, retrieval, GIS, calculators or code execution.

```mermaid
flowchart TD
    Form["Prefilled proposal form"] --> Prepare["Backend loads local JSON context"]
    Data["Prepared facts and 3 manual comparables"] --> Prepare
    Prepare --> Demand["Demand LLM"]
    Prepare --> Location["Location LLM"]
    Prepare --> Economics["Economics LLM"]
    Prepare --> Budget["Budget LLM"]
    Demand --> Recommend["One recommendation LLM"]
    Location --> Recommend
    Economics --> Recommend
    Budget --> Recommend
    Recommend --> Report["Four cards and final report"]
```

The backend loads the same prepared context into ordinary messages and runs the four analysts with `asyncio.gather`. Recommendation waits for the four outcomes. A normal live run makes **five model requests**.

- **Demand:** explain the supplied visitation/seasonality/need notes; report gaps.
- **Location:** explain the supplied access, facilities and environmental/legal notes.
- **Economics:** discuss supplied costs and implications; label rough assumptions.
- **Budget:** explain supplied cost, budget and funding conditions.
- **Recommendation:** SUPPORT / MODIFY / REJECT / INSUFFICIENT_EVIDENCE, reasons, suggested changes and limitations.

Exact affordability figures come from a tiny backend calculation over supplied inputs:
`budget_gap = max(0, estimated_cost - available_budget)`.
This is ordinary application code, never an LLM tool. Do not calculate a new ROI/forecast or present an invented model number as an observed fact. Missing inputs remain unknown.

## Prepared demo data

Use one small local JSON pack: region summary, demand notes, location/environment notes, cost/funding notes, about three manually selected similar tourism projects and a few source IDs/links. #20 prepares it. Similar projects are injected directly at startup and into the final recommendation; no embeddings, vector index or model-driven lookup.

Reuse already available material where helpful. Preserve observed/assumed/synthetic labels and distinguish full project cost from grant amounts. If a needed observation is unavailable, show unknown or use an explicitly synthetic scenario. Historical project descriptions are not evidence of successful outcomes. No Strava integration is required.

## Minimal stack and interface

- Python + FastAPI + a provider SDK; one async `call_llm(system_prompt, payload)` wrapper.
- A few small Pydantic models/typed dictionaries, four prompts and local JSON files.
- React/TypeScript page: prefilled form, Analyze button, spinner, four cards and recommendation.
- `GET /health` and **one `POST /assess`**. Browser waits for the final response.
- One configured model/provider, readable timeout/error and manual retry.
- A local saved report for a visibly labeled **Saved demo** mode if connectivity fails. Never present it as a new live run.

No Agent Framework, MCP, LangChain requirement, GIS engine, ingestion platform, live browsing, vector database, separate Judge, automatic quality-revision loop, ledger/version graph, background jobs, SSE, auth, deployment or mandatory PDF export. Monte Carlo, training and portfolio optimization are outside this demo.

## Four people, eight tasks

| Owner | START — work together | Follow-up |
|---|---|---|
| @strongsasha | [#2 Backend and plain LLM client](https://github.com/jeniaxhd/investAdvisor/issues/2) | [#13 Parallel runner and POST endpoint](https://github.com/jeniaxhd/investAdvisor/issues/13) |
| @bodikqq | [#3 Tiny shapes and role prompts](https://github.com/jeniaxhd/investAdvisor/issues/3) | [#6 Four tool-free analysts](https://github.com/jeniaxhd/investAdvisor/issues/6) |
| @hullss | [#8 One-page UI](https://github.com/jeniaxhd/investAdvisor/issues/8) | [#11 Plain recommendation](https://github.com/jeniaxhd/investAdvisor/issues/11) |
| @jeniaxhd | [#20 Prepared context and manual comparables](https://github.com/jeniaxhd/investAdvisor/issues/20) | [#16 Integration and rehearsal](https://github.com/jeniaxhd/investAdvisor/issues/16) |

Four initial issues #2/#3/#8/#20 are independently implementable with small local examples. Share the tiny proposal/result examples early; the UI can start from sample JSON and context preparation can start from a simple agreed field list. Keep one main task per person. Everyone helps finish #16.

Completion dependencies for follow-up tasks: #6 needs #3; #11 needs #3/#6; #13 needs #2/#3. These do not prohibit preparing independent prompts/UI wiring against a small example. #16 integrates the seven other active tasks.

Merged/archived: #4 -> #20, #5 -> #2, #7/#9/#10 -> #6, #12 -> #16, #14 -> #13, #15 -> #8. #17/#18/#19 are closed as not planned for this demo. Their earlier scope is not an implementation requirement.

## Tiny shared output

Proposal: description, location, estimated_cost, available_budget, currency, optional goals.

Each analyst: `role, summary, verdict, key_points[], assumptions[], missing_data[], source_ids[]`.
Verdict: positive / mixed / negative / unknown.

Recommendation: `outcome, rationale[], changes_or_next_steps[], limitations[]`.
Report retains the original proposal, four replies, recommendation, supplied-input budget figures and `live` / `saved_demo` mode.

No large evidence registry, confidence percentage or phase/result-version system is needed. Source IDs must come from the prepared pack; new factual observations must not be fabricated.

## Ready for the presentation

Show the prefilled proposal, four concurrent responses and one recommendation. Change the budget and show the resulting gap. Demonstrate one missing-data/error case and the clearly labeled saved fallback. Inspect actual model requests to confirm there are no tools/functions; verify the simple gap against hand-calculated inputs. A small fixture check and one end-to-end live rehearsal are enough.

Actual install/run commands and provider configuration belong in #2/#13/#16 once the application exists; do not invent commands here.

Current editable diagram: [parallel-workflow.drawio](docs/diagrams/parallel-workflow.drawio). The originally supplied [final_not_really.drawio](docs/diagrams/final_not_really.drawio) is historical and contains features removed from this demo.
