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

The live backend defaults to [data/poloniny-context.json](data/poloniny-context.json): relevant uploaded GeoJSON records for the Stakčín/Poloniny corridor, dated official PSK facts, three real manual comparables and explicit unknowns. See [data/README.md](data/README.md) for selection, provenance and exclusions. Proposed costs/budget remain illustrative form inputs. Existing `examples/context.json` and saved reports remain synthetic fixtures. If an existing backend `.env` still sets `ASSESS_CONTEXT_PATH=examples/context.json`, change it to `data/poloniny-context.json`.

The same prepared context is injected into all four analysts, Judge and recommendation; no embeddings, vector index or model-driven lookup. Models receive concise notes, not raw geometry or the full dataset inventory.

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
client is available in `backend/llm_client.py`; the retry/assessment runner remains
separate work. Judge and recommendation functions from #11 are in
`investadvisor/review.py`; see [docs/review.md](docs/review.md) for the two-call
handoff, approval gate and explicit unavailable-review behavior. Generated
user-facing text is Slovak. Fake model responses are used only by offline tests.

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

## Local backend (Issue #2)

The Python backend exposes `GET /health` and `POST /assess`. The independent
single-round runner and explicit saved-report mode are implemented for #13;
production live review integration awaits #11. See
[the assessment API documentation](docs/assessment.md) for requests, saved mode,
configuration, error handling and the unresolved retry-policy discrepancy.
Current live requests return 503 before any LLM call until real #11 components
are available; saved mode works without credentials.

Use **Python 3.11+**. Runtime dependencies are FastAPI, Uvicorn, the Anthropic Python
SDK and python-dotenv (`requirements.txt`); tests add pytest, httpx and the SDK's
httpx2 transport (`requirements-dev.txt`). The runtime requirements also include the existing
`requirements-contracts.txt` so shared contracts keep their Pydantic v2 constraint.
**Anthropic is the only supported provider**, matching the parser merged in #22.
Both components use `ANTHROPIC_API_KEY` and `INVESTADVISOR_MODEL`. Set one model
available to your account; the async wrapper requires an explicit model and does
not fall back to another provider.

Run all commands from the repository root. On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item backend/.env.example backend/.env
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

On macOS/Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp backend/.env.example backend/.env
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

For runtime dependencies alone, install `requirements.txt` instead. In another
terminal, check `http://127.0.0.1:8000/health` (or run
`curl.exe http://127.0.0.1:8000/health` in PowerShell). It returns
`{"status":"ok"}` even if no `.env`, API key or model is configured. Health is a
local application check and does not contact the provider.

Edit `backend/.env` before using the LLM client:

```dotenv
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=your_api_key_here
INVESTADVISOR_MODEL=your_model_here
LLM_TIMEOUT=30
LLM_FAKE=0
```

Replace the key/model placeholders for live calls. Keep credentials on the backend;
never put them in frontend configuration. `.env` files are ignored by Git.
`backend/llm_client.py` loads `backend/.env`, then the root `.env` used by the
parser. Existing process variables take precedence, followed by `backend/.env`;
root `.env` supplies any missing values. If reusing the parser's root `.env`, set
`INVESTADVISOR_MODEL` explicitly there. Restart the process after editing either
file. Configuration is validated when `call_llm()` runs, independently of health.
`LLM_TIMEOUT` is read dynamically as seconds and must be finite and greater than
zero; `LLM_FAKE` must be `0` or `1`.

For development without credentials, set **`LLM_FAKE=1`** in `backend/.env` (or set
`$env:LLM_FAKE='1'` in PowerShell / `export LLM_FAKE=1` in a shell). Fake mode skips
key/model validation, constructs no API client and returns the same valid JSON
text every time, including `"synthetic": true`. This is a **synthetic development
response**, not an analysis, saved report or live model result.

Minimal usage, shared by Issues #6, #11 and #13:

```python
import asyncio
from backend.llm_client import LLMError, call_llm, parse_llm_json

async def example():
    try:
        response_text = await call_llm(
            "Use only the supplied context. Return a JSON object.",
            {"location": "Prešov", "notes": "Synthetic example; facts unknown."},
        )
        print(parse_llm_json(response_text))
    except (LLMError, ValueError) as error:
        print(f"LLM unavailable or invalid JSON: {error}")

asyncio.run(example())
```

`payload` accepts text or a dictionary (serialized with
`json.dumps(..., ensure_ascii=False)`). `call_llm()` always returns model text;
plain text needs no parsing. The optional `parse_llm_json()` helper accepts a JSON
object, including surrounding Markdown `json` code fences, and rejects malformed
JSON or non-object results. It does not repair JSON or validate a domain schema.

Live mode makes one ordinary Anthropic Messages request with `model`, `system`,
one user message and a 2,000-token output cap (matching the parser). The SDK
receives one timeout setting and `max_retries=0`;
there are no automatic retries, tools, function definitions, search or agent
features. Configuration errors, provider HTTP/connectivity errors, timeouts and
empty replies raise readable `LLMError` messages without including credentials or
provider error bodies. JSON parsing errors raise `ValueError`. Retry manually if
appropriate. Configuration failures use the `LLMConfigurationError` subclass of
`LLMError`; callers must correct configuration rather than retry those failures.
The wrapper itself never retries. The #13 implementation currently follows the
issue's single-round/manual-retry requirement; its discrepancy with the team's
bounded-repeat plan is recorded in [docs/assessment.md](docs/assessment.md).
See the [official Python SDK documentation](https://platform.claude.com/docs/en/api/sdks/python).

Run the tests from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

On macOS/Linux use `.venv/bin/python -m pytest -q`. Tests exercise startup/health,
fake mode, configuration and JSON parsing, plus the real SDK against a mocked
HTTP transport to verify messages, Unicode serialization, timeouts, disabled
retries and absence of tool/function parameters. An integration check passes a
shared analyst prompt and the synthetic context fixture through this same wrapper,
then validates the mocked JSON response against the shared contract. Real HTTP
transports are blocked during backend tests; no paid API requests are made.

## Run the local frontend

Requires Node.js 22.18+ (Node 24 recommended).

```sh
cd frontend
npm ci
npm run dev
```

The Slovak UI opens in **Uložené demo** mode with five fixed synthetic examples: the shared baseline, lower budget, unavailable analyst/Judge, missing budget, and an unsupported claim flagged by Judge. No model credentials or backend are needed for those examples. **Naživo** is wired to `POST /assess` for the later backend integration. See [frontend/README.md](frontend/README.md) for the walkthrough, checks and API handoff.

Backend install/run commands are above. The assessment API is described in
[docs/assessment.md](docs/assessment.md); live Judge/Recommendation integration
remains blocked on #11, followed by the #16 rehearsal.

Current editable diagram: [parallel-workflow.drawio](docs/diagrams/parallel-workflow.drawio). The originally supplied [final_not_really.drawio](docs/diagrams/final_not_really.drawio) is historical and contains features removed from this demo.
