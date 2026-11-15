# InvestAdvisor — small hackathon demo

Updated: 14 November 2026. This is the agreed **demo-only plan**. The local UI and assessment API are integrated. Saved demo works without credentials; the new batch workflow has offline integration coverage; the earlier single-project live rehearsal is historical.

A municipality enters a place, goals/problem and available budget. The system compares three prepared demo concepts — parking, a cottage and public toilets — and recommends the highest-scoring eligible option, or explains why none qualifies. The user never chooses the facility type.

## One scored assessment, six plain model calls

Four tool-free analysts run concurrently: Demand, Location, Economics and Budget.
Each assesses all three demo concepts in one batched request. Judge reviews all
results in one request and assigns **20 integer scores from 1–10 per concept**: four criteria
per analyst and four overall criteria. The backend computes each concept’s equally weighted
mean (fixed denominator 20), five group averages and a **7.00/10 threshold**, then
selects the highest-scoring ACCEPTED concept (stable registry order for exact ties).

- Below 7.00: **Zámer sa v tejto podobe neodporúča**. Stop; no automatic full repeat.
- At least 7.00, with adequate evidence and no critical blocker: **Odporúčané na
  ďalšiu prípravu**. This is concept screening, not a permit or funding approval.
- An unavailable Judge/analyst or a high-scoring case with material missing evidence
  yields **Rozhodnutie nie je možné dokončiť**. Never invent missing facts.
- A known financing gap, a critical blocker or unresolved error prevents acceptance
  even with a high mean. The report explains the actual reason.

A final tool-free recommendation explains all three deterministic results, why the
winner was selected and why alternatives were not, next steps and limitations. It cannot reverse the backend gate.
Normal runs make six requests; only a technically failed analyst gets one retry.
There are no score-driven retries, searches, model tools, agents or frameworks.

```mermaid
flowchart TD
    Form["Place, goals and budget"] --> Pack["Prepared local context"]
    Pack --> Demand["Demand"]
    Pack --> Location["Location"]
    Pack --> Economics["Economics"]
    Pack --> Budget["Budget"]
    Demand --> Judge["Judge: 20 scores per option"]
    Location --> Judge
    Economics --> Judge
    Budget --> Judge
    Judge --> Gate["Backend: mean, threshold and blockers"]
    Gate --> Explain["Recommendation: reasons and next steps"]
    Explain --> Report["Decision, scores, statistics and comparables"]
```

All scores are judgments about documented readiness, not probabilities or measured
returns. Unknown criteria receive conservative readiness scores, with explicit
unknown labels. See [the rubric and decision rules](docs/scoring.md).

## Place-first demo with real local evidence

The default form asks to improve tourist services in **Nová Sedlica**, with a model
available budget of €240,000. It does not contain a selected building type or a
construction-cost input. Prepared concepts in data/demo-candidates.json provide
clearly synthetic costs: parking €65,000, 8-bed cottage €240,000 and public toilets
€45,000. These are demo assumptions, not supplier quotes or verified estimates.

For locations containing Nová Sedlica (accents optional), the backend selects
[data/cottage-context.json](data/cottage-context.json). It contains 12 sourced
statistics: 2024 guests, guest-nights and accommodation revenue for Kyčera,
Grófske chyžky and the information centre, plus their published permanent bed
capacities. The three accommodation facilities, P+R Eurocamp and the 2026 public
toilets at Beliansky rybník are five manual comparables with explicit differences. Construction costs and years are unknown; revenue is not profit and
these facilities do not establish unmet demand for another cottage.

Other locations retain the prepared Stakčín/Poloniny pack in
[data/poloniny-context.json](data/poloniny-context.json); it is regional context,
not evidence for arbitrary sites. ASSESS_CONTEXT_PATH explicitly overrides pack
selection. Do not pin it to the old synthetic fixture when rehearsing live.

Saved examples compare all three concepts using real historical context and
synthetic analyses/scores. A second, clearly hypothetical dataset supplies complete
prerequisites for public toilets to demonstrate the accepted recommendation. The accepted assumptions are NEVER loaded as live evidence.
Saved examples remain visibly labeled **Uložené demo** and are never silent fallbacks.

## Minimal implementation

Python/FastAPI, asyncio.gather, one Anthropic provider wrapper, Pydantic contracts
and React/TypeScript. Each request is ordinary system/user messages without tools.
Backend arithmetic computes only supplied budget gaps and the fixed score gate.
No fabricated observed ROI, demand forecast or occupancy rate. Candidate construction prices are explicitly synthetic demo assumptions.

The report includes the original request, three assessed concepts, four analyses
and a 20-item scorecard per concept, five group averages, reasons for the final
choice or no recommendation, dated statistics,
comparable descriptions and source links. Generated user-facing text is Slovak.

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

## Contracts and implementation

Contracts: [shared/contracts.py](shared/contracts.py). Fixed scoring rubric:
[shared/rubric.json](shared/rubric.json). Decision gate:
[shared/scoring.py](shared/scoring.py). Judge/recommendation prompts:
[shared/review_prompts.py](shared/review_prompts.py).

The place-first runner is backend/opportunities.py and POST /recommend. Legacy
single-project assessment is in backend/assessment.py, the review calls in
investadvisor/review.py, and the UI in frontend/src/App.tsx. See docs/scoring.md
for current fields and behavior; older repeat-loop notes are superseded.

The minimal interface uses shared CSS tokens, a common Button and local topic
images while retaining the place-first comparison, sources and 20-criterion
scorecards. Budget details show remaining funds and coverage without combining
independent improvement alternatives.

Legacy POST /assess estimates cost once before the scored round (seven calls
without technical retries). It ignores the old user cost field and validates a
conditional low/base/high estimate and itemized totals. Its optional cost and
improvement fields do not change the six-call POST /recommend workflow, whose
three prepared candidate costs remain explicitly synthetic demo assumptions.

## Run locally

Requires Python 3.11+ and Node.js 22.18+ (Node 24 recommended). Run from the
repository root. No credentials are needed for the saved-demo presentation.

**macOS/Linux — backend:**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp backend/.env.example backend/.env
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**Windows PowerShell — backend:**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item backend/.env.example backend/.env
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**Second terminal — frontend (all platforms):**

```sh
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/recommend` (and legacy `/assess`) to port 8000; no separate
CORS setup is needed. `GET http://127.0.0.1:8000/health` returns `{"status":"ok"}`
without contacting Claude. The UI alone also works with the backend stopped.

For **Naživo**, set `ANTHROPIC_API_KEY` and `INVESTADVISOR_MODEL` to your supplied
key and an available model in `backend/.env`, leave `LLM_FAKE=0`, then restart the
backend. For a key not scoped to a workspace, also set `ANTHROPIC_WORKSPACE_ID`
from Claude Console → Settings → Workspaces. Keep keys server-side. The wrapper loads `backend/.env`, then root
`.env`; process variables take precedence. `LLM_TIMEOUT=300` is recommended for the batched 60-score Judge output; it sets the SDK timeout
per call, with SDK retries disabled. Only Anthropic is supported.

`LLM_FAKE=1` is a generic client-development response, **not a working assessment**.
Use **Uložené demo** for the no-key walkthrough. Live errors remain errors and
never silently select a saved report. Backend explanations are displayed in the UI.
The browser waits up to ten minutes by default; adjust `VITE_ASSESS_TIMEOUT_MS`
when increasing the provider timeout.

## Rehearse the updated demo

1. Open Uložené demo → **Dostupné historické podklady**. Inspect all three
   options and the no-recommendation result. Expand each to inspect its 20 scores.
2. Select **Doplnené podmienky · hypotetický scenár**. Public toilets are
   recommended at 8.00/10; the fulfilled prerequisites are explicitly synthetic.
3. Switch to Naživo and load Nová Sedlica. The hypothetical request is reset to
   the ordinary place-first example. One real run makes six model requests.
4. Enter another goal/budget in live mode; every candidate must retain those
   original inputs. Edited saved requests cannot reuse an unrelated report.

Run `.venv/bin/python -m pytest -q`, then frontend `npm test` and `npm run build`.
Checks cover threshold boundaries, strict scores, complete criteria, source IDs,
blockers, unknown figures, ordinary SDK messages, six-call ordering and failure
handling. Test stand-ins do not establish live model reasoning quality.

The earlier 14 November live parking rehearsal predates the scoring change.
See [docs/rehearsal.md](docs/rehearsal.md) for historical notes. Current editable
workflow: [parallel-workflow.drawio](docs/diagrams/parallel-workflow.drawio).
