# InvestAdvisor — small hackathon demo

Updated: 15 November 2026. This is the agreed **demo-only plan**. The local UI and assessment API are integrated. Saved demo works without credentials; a real Claude baseline rehearsal has passed through the running UI and API.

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
    Report --> PDF["Three downloadable PDF dossiers"]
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

## PDF dossiers in the updated interface

The default saved scenario **Chata v Novej Sedlici · prezentačné demo** recommends
cottage at **8.55/10**, ahead of toilets (7.55) and parking (7.15). Prepared project
conditions and scores are explicitly hypothetical; real public sources provide
regional evidence. Live scoring and existing historical scenarios stay unchanged.
Switching to live mode resets hypothetical inputs to the ordinary Nová Sedlica
example.

Each of the three candidate cards uses the shared Button and semantic theme tokens
for **Stiahnuť podrobný report PDF**. All saved scenarios have offline PDF assets;
only an exact complete snapshot can reuse them. Static paths under
`/reports/<scenario>/` are served by Vite, while **POST /reports/{candidate_id}.pdf**
exports validated changed/live comparisons through the backend. The proxy matches
only that API shape, so it cannot intercept saved files and cause HTTP 404.

The cottage dossier has 18 pages: budget and location basis, four full analyses,
20 scores, historical statistics, financial sensitivity, budget stress, unknowns,
risks, real comparables, a 90-day preparation plan and clickable sources. The two
other presentation PDFs have 13 pages each. Only the exact canonical saved cottage
scenario receives its hypothetical financial appendices. Export makes no model
calls and cannot change the decision or force a cottage winner in live mode.

See [docs/pdf-reports.md](docs/pdf-reports.md) for evidence scope and calculations.
Rebuild static assets after editing report content or fixtures:

```sh
.venv/bin/python scripts/build_cottage_demo.py
.venv/bin/python scripts/build_pdf_reports.py
```

Demo walkthrough: keep **Uložené demo**, choose the cottage presentation scenario,
click **Nájsť odporúčanie**, then use each card's PDF button. This works without
backend credentials. The existing shared-budget details and optional legacy cost
estimates/improvement fields are preserved.

## Rehearse without a key

1. Leave **Uložené demo** selected, choose the baseline and click **Posúdiť návrh**.
   Show four cards, Judge review, recommendation and supplied €120,000 cost /
   €90,000 budget / €30,000 gap. All saved results are prewritten synthetic examples.
2. Choose **Rovnaký návrh · nižší rozpočet**. Its fixed €30,000 budget gives a
   €90,000 gap. Editing a saved proposal requires restoring its matching inputs.
3. Choose **Nepodložené tvrdenie · výhrada Judge**. Show Demand's deliberately
   unsupported 25% growth claim, Judge's error and the recommendation addressing it.
4. Show **Nedostupný Judge · chybový príklad**, then **Chýbajúci rozpočet · neznáme
   údaje**. Missing evidence stays unknown; an unavailable Judge cannot imply approval.
5. Expand context and comparables: synthetic/assumed/observed labels and grant vs
   full-project costs remain visible. Saved reports use synthetic context; live mode uses the prepared Poloniny snapshot.
   Local demand, parcel permissions and investment outcomes remain unknown.
6. Try **Naživo** without a configured key: show the readable error and explicitly
   return to **Uložené demo**. A saved result is never presented as a fresh model run.

For a provider-independent integration rehearsal:

```sh
.venv/bin/python -m pytest -q
cd frontend
npm test
npm run build
```

On Windows, replace the Python path with `.\.venv\Scripts\python.exe`.
`tests/test_integration.py` runs the actual `/assess` endpoint, analysts, Judge,
recommendation and Anthropic SDK. Only provider HTTP is replaced with deterministic
fixtures. It checks overlapping analyst calls, six-request ordering, a second
budget, missing budget, an unsupported-claim fixture, one technical retry, partial
unavailability, fixed inputs/feedback and the three-round limit. Every SDK request
is inspected for ordinary messages with no tools/functions/search configuration.
These tests verify integration, **not Claude's reasoning quality**.

The live baseline was verified on 14 November 2026 with `claude-sonnet-4-6`: four
analysts, Judge and recommendation completed three rounds, retained the €30,000 gap
and returned REJECT. See [docs/rehearsal.md](docs/rehearsal.md) for the check record
and additional manual scenarios.
See [docs/assessment.md](docs/assessment.md) for endpoint/configuration details and
[frontend/README.md](frontend/README.md) for the detailed UI walkthrough.

Current editable diagram: [parallel-workflow.drawio](docs/diagrams/parallel-workflow.drawio).
The originally supplied [final_not_really.drawio](docs/diagrams/final_not_really.drawio)
is historical and contains features removed from this demo.
