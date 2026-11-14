# InvestAdvisor — small hackathon demo

Updated: 14 November 2026. This is the agreed **demo-only plan**. A local frontend for #8 is available in `frontend/`; the live backend/model workflow remains separate work.

A municipality enters a tourism-investment idea and sees four short analyses and one recommendation. Demonstrate one prepared Prešov/Poloniny trailhead-parking example first.

## Six plain model calls, with bounded repeats

**All four analysts are tool-free LLM calls.** Judge and final recommendation are also tool-free calls. No model receives tool/function definitions, web search, retrieval, GIS, calculators or code execution.

```mermaid
flowchart TD
    Form["Prefilled proposal form"] --> Prepare["Backend loads local JSON context"]
    Data["Prepared facts and 3 manual comparables"] --> Prepare
    Prepare --> Demand["Demand LLM"]
    Prepare --> Location["Location LLM"]
    Prepare --> Economics["Economics LLM"]
    Prepare --> Budget["Budget LLM"]
    Demand --> Judge["One Judge LLM review"]
    Location --> Judge
    Economics --> Judge
    Budget --> Judge
    Judge --> Repeat{"MODIFY or REJECT, repeats left?"}
    Repeat -->|"Yes: feedback, same inputs; at most twice"| Prepare
    Repeat -->|"No"| Recommend["One recommendation LLM"]
    Recommend --> Report["Four cards, Judge review and final report"]
```

The backend loads the same prepared context into ordinary messages and runs the four analysts with `asyncio.gather`. Judge waits for the four outcomes; recommendation waits for Judge. A normal live run makes **six model requests**. Judge project outcomes MODIFY or REJECT trigger all four analysts and Judge again, at most twice (three rounds total, up to 16 calls excluding technical retries). Proposal, context and budget figures remain fixed; analysts receive the previous Judge review. SUPPORT, INSUFFICIENT_EVIDENCE or an unavailable Judge stops repetition. A negative conclusion may remain negative.

- **Demand:** explain the supplied visitation/seasonality/need notes; report gaps.
- **Location:** explain the supplied access, facilities and environmental/legal notes.
- **Economics:** discuss supplied costs and implications; label rough assumptions.
- **Budget:** explain supplied cost, budget and funding conditions.
- **Judge:** flag contradictions, unsupported claims, unknown source IDs and budget mismatches using only supplied material. Return PASS / WARN / INSUFFICIENT_EVIDENCE for review quality, a separate project_outcome (SUPPORT / MODIFY / REJECT / INSUFFICIENT_EVIDENCE) and a short issue list. Backend code controls bounded repeats; Judge does not invoke tools or verify externally.
- **Recommendation:** SUPPORT / MODIFY / REJECT / INSUFFICIENT_EVIDENCE, reasons, suggested changes and limitations, explicitly addressing Judge flags.

Exact affordability figures come from a tiny backend calculation over supplied inputs:
`budget_gap = max(0, estimated_cost - available_budget)`.
This is ordinary application code, never an LLM tool. Do not calculate a new ROI/forecast or present an invented model number as an observed fact. Missing inputs remain unknown.

## Prepared demo data

Use one small local JSON pack: region summary, demand notes, location/environment notes, cost/funding notes, about three manually selected similar tourism projects and a few source IDs/links. #20 prepares it. Similar projects are injected directly at startup and into Judge and the final recommendation; no embeddings, vector index or model-driven lookup.

Reuse already available material where helpful. Preserve observed/assumed/synthetic labels and distinguish full project cost from grant amounts. If a needed observation is unavailable, show unknown or use an explicitly synthetic scenario. Historical project descriptions are not evidence of successful outcomes. No Strava integration is required.

## Minimal stack and interface

- Python + FastAPI + a provider SDK; one async `call_llm(system_prompt, payload)` wrapper.
- A few small Pydantic models/typed dictionaries, four analyst prompts, a Judge prompt, a recommendation prompt and local JSON files.
- React/TypeScript page: prefilled form, Analyze button, spinner, four cards, compact Judge status/issues and recommendation.
- `GET /health` and **one `POST /assess`**. Browser waits for the final response.
- One configured model/provider and readable timeout/error. Retry only a technically failed analyst once; after that show unavailable. Successful siblings are retained unless a full repeat is triggered by Judge. Manual retry remains available for a new run.
- A local saved report for a visibly labeled **Saved demo** mode if connectivity fails. Never present it as a new live run.

No Agent Framework, MCP, LangChain requirement, GIS engine, ingestion platform, live browsing, vector database, unbounded revision loop, ledger/version graph, background jobs, SSE, auth, deployment or mandatory PDF export. Monte Carlo, training and portfolio optimization are outside this demo.

## Four people, eight tasks

| Owner | START — work together | Follow-up |
|---|---|---|
| @strongsasha | [#2 Backend and plain LLM client](https://github.com/jeniaxhd/investAdvisor/issues/2) | [#13 Parallel runner and POST endpoint](https://github.com/jeniaxhd/investAdvisor/issues/13) |
| @bodikqq | [#3 Tiny shapes and role prompts](https://github.com/jeniaxhd/investAdvisor/issues/3) | [#6 Four tool-free analysts](https://github.com/jeniaxhd/investAdvisor/issues/6) |
| @hullss | [#8 One-page UI](https://github.com/jeniaxhd/investAdvisor/issues/8) | [#11 Judge + recommendation](https://github.com/jeniaxhd/investAdvisor/issues/11) |
| @jeniaxhd | [#20 Prepared context and manual comparables](https://github.com/jeniaxhd/investAdvisor/issues/20) | [#16 Integration and rehearsal](https://github.com/jeniaxhd/investAdvisor/issues/16) |

Four initial issues #2/#3/#8/#20 are independently implementable with small local examples. Share the tiny proposal/result examples early; the UI can start from sample JSON and context preparation can start from a simple agreed field list. Keep one main task per person. Everyone helps finish #16.

Completion dependencies for follow-up tasks: #6 needs #3; #11 needs #3/#6; #13 needs #2/#3. These do not prohibit preparing independent prompts/UI wiring against a small example. #16 integrates the seven other active tasks.

Merged/archived: #4 -> #20, #5 -> #2, #7/#9/#10 -> #6, #12 -> #11, #14 -> #13, #15 -> #8. #17/#18/#19 are closed as not planned for this demo. Their earlier scope is not an implementation requirement.

## Tiny shared output

Implemented contracts, prompts and JSON fixtures: [docs/contracts.md](docs/contracts.md).
The four single-attempt async analyst functions from #6 are in
`investadvisor/analysts.py`; see [docs/analysts.md](docs/analysts.md) for the Claude
client and runner handoff. They require #2's async `call_llm` wrapper; the provider
client and retry/assessment runner remain separate work. Generated user-facing
text is Slovak. Fake analyst responses are used only by offline tests.

Proposal: description, location, estimated_cost, available_budget, currency, optional goals.

Each analyst: `role, availability, error, summary, verdict, key_points[], assumptions[], missing_data[], source_ids[]`.
Verdict: positive / mixed / negative / unknown.

JudgeReview: `availability, error, status, project_outcome, issues[{role, severity, message}], summary, limitations[]`.
Status: PASS / WARN / INSUFFICIENT_EVIDENCE. Separate project_outcome: SUPPORT / MODIFY / REJECT / INSUFFICIENT_EVIDENCE. MODIFY and REJECT trigger bounded repeats in #13; no model changes supplied facts. Unavailable results include an error and cannot imply a completed review.

Recommendation: `outcome, rationale[], changes_or_next_steps[], limitations[]`.
Report retains the original proposal, prepared context, final four replies, final Judge review, recommendation, supplied-input budget figures, `live` / `saved_demo` mode and `analysis_rounds` (1–3). No round history is required. Context notes carry text, kind (observed/assumed/synthetic) and source_ids.

No large evidence registry, confidence percentage or phase/result-version system is needed. Source IDs must come from the prepared pack; new factual observations must not be fabricated.

## Ready for the presentation

Show the prefilled proposal, four concurrent responses, one Judge review and one recommendation. A contradictory/unsupported fixture must produce a visible Judge flag addressed by the recommendation. If Judge is unavailable, label it unavailable and return INSUFFICIENT_EVIDENCE; never imply review passed. Change the budget and show the resulting gap. Demonstrate one missing-data/error case, the two-repeat limit and the clearly labeled saved fallback. Inspect actual model requests to confirm there are no tools/functions; verify the simple gap against hand-calculated inputs. A small fixture check and one end-to-end live rehearsal are enough.

## Run the local frontend

Requires Node.js 22.18+ (Node 24 recommended).

```sh
cd frontend
npm ci
npm run dev
```

The Slovak UI opens in **Uložené demo** mode with four fixed synthetic examples: the shared baseline, lower budget, unavailable analyst/Judge, and missing budget. No model credentials or backend are needed for those examples. **Naživo** is wired to `POST /assess` for the later backend integration. See [frontend/README.md](frontend/README.md) for the walkthrough, checks and API handoff.

Backend install/run commands and provider configuration belong in #2/#13/#16 once that application exists.

Current editable diagram: [parallel-workflow.drawio](docs/diagrams/parallel-workflow.drawio). The originally supplied [final_not_really.drawio](docs/diagrams/final_not_really.drawio) is historical and contains features removed from this demo.

