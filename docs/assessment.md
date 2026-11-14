# Assessment API and single-round runner — Issue #13

The existing FastAPI app now has `POST /assess` and the unchanged `GET /health`.
The independent runner, budget calculation, context loading, saved mode and error
handling are implemented. **Production live integration is blocked by Issue #11:**
current main has no Judge or Recommendation implementation. An ordinary live
request returns a readable **503 before any model call**, rather than guessing
imports, inventing prompts or substituting fake/saved findings.

`backend/assessment.py` uses the actual `investadvisor.analysts.ANALYSTS` functions
and their `call_llm` / `judge_feedback` keyword arguments. `backend/llm_client.py`
remains the only async SDK wrapper. The runner's review callbacks and FastAPI
dependency overrides allow **test-only** Judge/Recommendation stand-ins. They are
not claims about #11's future function names or signatures. When #11 is available,
adapt its actual functions in `get_review_stages()`; no production review adapter
or prompt has been fabricated here.

## Run and check

Use Python 3.11+ and the environment setup in the root README. From the repository
root in Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod 'http://127.0.0.1:8000/assess?mode=saved_demo' -Method Post -ContentType 'application/json' -Body (Get-Content examples/proposal.json -Raw)
# Currently returns 503 explaining the missing #11 integration:
Invoke-RestMethod 'http://127.0.0.1:8000/assess' -Method Post -ContentType 'application/json' -Body (Get-Content examples/proposal.json -Raw)
```

On macOS/Linux use `.venv/bin/python` in place of the Windows executable and:

```sh
curl http://127.0.0.1:8000/health
curl 'http://127.0.0.1:8000/assess?mode=saved_demo' -H 'Content-Type: application/json' --data-binary @examples/proposal.json
```

## Request and response

The JSON body is the existing shared `Proposal`, also sent by the frontend:

```json
{
  "description": "Návrh parkoviska pri turistickom chodníku",
  "location": "Poloniny",
  "estimated_cost": 120000,
  "available_budget": 90000,
  "currency": "EUR",
  "goals": ["Zlepšiť prístup k chodníku"]
}
```

`goals` defaults to an empty list. All other fields are required. Unknown cost or
budget is explicit `null`; strings, negative/nonfinite amounts, blank descriptions
or locations, extra fields and malformed JSON are rejected with FastAPI's 422
validation response. Currency is an explicit uppercase three-letter code.

Success returns the existing validated `Report` (see [contracts.md](contracts.md)):
`proposal`, `context`, four `results`, `judge_review`, `recommendation`,
`budget_figures`, `mode`, `analysis_rounds`. The original proposal/context and
backend figures are retained. User-facing generated/error text is Slovak.

For live execution with review stages connected, the runner:

1. Computes the gap with Decimal, then converts to the shared numeric wire format.
   If either amount is null, gap is null. The shared BudgetFigures model checks it.
   If a difference cannot be represented exactly by the shared numeric contract,
   the API returns a readable 422 instead of silently rounding it or returning 500.
2. Starts all four actual analysts using `asyncio.gather`. All receive the same
   proposal/context/figures and `judge_feedback=None`. A malformed/wrong-role/
   unknown-source/provider-failed response marks only that analyst unavailable;
   successful siblings remain intact. No raw provider exception is exposed.
3. Waits for every analyst outcome before Judge; waits for Judge before
   Recommendation. Each stage gets freshly serialized inputs.
4. Returns `mode=live`, `analysis_rounds=1`. A successful single run has six model
   calls once real #11 adapters exist; current six-call checks use offline mocks.

Judge failure/invalid output produces an explicitly unavailable Judge with both
status and project outcome `INSUFFICIENT_EVIDENCE`, and an ordinary backend
Recommendation with that same outcome. It **does not call** the normal
Recommendation stage or imply PASS. Recommendation failure returns 502 rather
than fabricating a successful result. Invalid provider configuration returns a
sanitized 503. Request cancellation propagates; no background assessment survives
as an intentionally detached job.

## Retry-policy discrepancy

The inspected GitHub Issue #13 still requires manual retry and no automatic quality
correction; it has no comment resolving the discrepancy. README's overall plan,
AGENTS.md and contracts documentation describe automatic bounded repeats instead.
Following the explicit task instruction, **this implementation makes one attempt
per analyst, one Judge call and one Recommendation call, without technical retries
or MODIFY/REJECT reruns**. `analysis_rounds=1`. SDK `max_retries=0` is unchanged.
Manual retry is a new user-initiated request. The conflicting team-wide plan and
historical fixtures are preserved for the team to resolve.

## Explicit saved demo

`POST /assess?mode=saved_demo` reads a local saved `Report`, validates it and always
labels the response `mode=saved_demo`. It works without #11 or API credentials and
makes no model calls. The body must match the saved proposal, including goals;
otherwise 409 explains that the snapshot belongs to another proposal. Use
`examples/proposal.json` with the default saved snapshot. A missing/invalid saved
file returns 503. The default report is a **synthetic, prewritten example**, not
observed data or a new assessment. Its historical `analysis_rounds` is retained.

Live failures never automatically fall back to saved data. Only `live` and
`saved_demo` are accepted modes. The existing UI continues to serve its four
saved scenarios locally; this additive server query does not change its request
body or require frontend edits.

## Configuration and frontend handoff

- `ASSESS_CONTEXT_PATH`: local PreparedContext JSON; default
  `data/poloniny-context.json`. This is the selected Poloniny regional snapshot;
  see [data/README.md](../data/README.md) for sources, periods and limitations.
  Proposal money remains illustrative. Existing `.env` overrides pointing to
  `examples/context.json` must be updated or they will still load synthetic data.
  Unknown/duplicate source IDs and invalid notes are rejected before model calls.
  A missing/invalid live context returns 503.
- `ASSESS_SAVED_REPORT_PATH`: local Report JSON; default `examples/report.json`.
- Relative paths resolve from the repository root, independently of process cwd.
  Paths are server configuration, never accepted from the browser.
- Existing `ANTHROPIC_API_KEY`, `INVESTADVISOR_MODEL`, `LLM_PROVIDER=anthropic`,
  `LLM_TIMEOUT` and `LLM_FAKE` retain #2's behavior. `LLM_TIMEOUT` is the one SDK
  timeout per request; there is no extra retry layer. `LLM_FAKE=1` returns generic
  synthetic client JSON; it is **not** a fake production analyst/Judge workflow.
  Use explicit saved mode for a valid offline report.
- Vite already proxies `/assess` to `http://127.0.0.1:8000`; run the frontend
  normally and keep its JSON field names. No CORS is needed through that proxy.
  Direct cross-origin hosting would need a deliberately configured backend CORS
  policy; this change does not enable permissive CORS or modify frontend code.

## Offline verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests exercise the actual endpoint, shared models and real four analyst functions
with a mocked LLM. A barrier proves concurrent starts; stage checks prove ordering
and six calls without reruns. They cover Decimal/null figures, invalid input and
context, unknown source IDs, unavailable components, cancellation, configuration,
sanitized errors and explicit saved examples. Both httpx/httpx2 real transports
are blocked in backend tests. No paid API request is made. These tests do not
claim real #11 production integration or verify model reasoning quality.
