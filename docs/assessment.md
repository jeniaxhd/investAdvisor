> Current behavior: [Scored recommendation](scoring.md) supersedes the earlier full-repeat and unscored outcome rules below. Historical rehearsal results do not validate the new scoring flow.

# Assessment API

The integrated FastAPI app in `backend/main.py` uses the existing four analyst
functions and real Judge/Recommendation functions through one injected
`backend.llm_client.call_llm`. No agent framework, background job or model tools.

Run the two terminals using the root [README](../README.md). `GET /health` checks
the local process only and needs no credentials. Vite proxies `/assess` to port 8000.

## Request and response

`POST /assess` accepts a shared `Proposal`. Use `examples/proposal.json`:

```sh
curl http://127.0.0.1:8000/assess -H 'Content-Type: application/json' --data-binary @examples/proposal.json
```

`description`, `location`, `estimated_cost`, `available_budget` and `currency` are
required; `goals` defaults to `[]`. Unknown amounts are explicit `null`. Blank
text, extra fields, negative/nonfinite/string amounts and malformed JSON return
422. Currency is an explicit uppercase three-letter code. No currency conversion.

The final validated `Report` retains original proposal/context, four analyst
results, final Judge review, recommendation, supplied budget figures, `mode` and
`analysis_rounds` (1–3). User-facing text is Slovak; see [contracts.md](contracts.md).

1. Load/validate local context before model calls. Compute
   `max(0, estimated_cost - available_budget)` with Decimal; null stays null.
   A gap that cannot be represented exactly by the numeric contract returns 422.
2. Start all four analysts with `asyncio.gather`. Retry only a technically failed
   analyst once (provider failure or malformed/invalid output), preserving successful
   siblings. Configuration errors are not retried. Persistent failure is marked
   unavailable, with no fabricated findings or source IDs.
3. Judge waits for all four outcomes. MODIFY/REJECT reruns all four analysts and
   Judge with the previous review as feedback, at most twice. Original proposal,
   context and figures remain fixed. SUPPORT, INSUFFICIENT_EVIDENCE or unavailable
   Judge stops the loop. Negative results may remain negative.
4. Call Recommendation once after the final Judge. A normal single round has six
   model requests. Three rounds have 16 excluding technical retries (28 if every
   analyst needs one retry in every round). The provider wrapper has `max_retries=0`.

An unavailable/malformed Judge produces an explicitly unavailable review and
INSUFFICIENT_EVIDENCE recommendation without another model call. Recommendation
failure returns sanitized 502; bad provider configuration or missing/invalid local
context returns sanitized 503. The frontend displays the explanation and offers
manual retry or an explicit saved example. Cancellation propagates. Live failures
never silently load saved reports.

## Saved demo without credentials

```sh
curl 'http://127.0.0.1:8000/assess?mode=saved_demo' -H 'Content-Type: application/json' --data-binary @examples/proposal.json
```

PowerShell equivalent:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/assess?mode=saved_demo' -Method Post -ContentType 'application/json' -Body (Get-Content examples/proposal.json -Raw)
```

This validates a local snapshot and always returns `mode=saved_demo`, with no model
calls. The proposal must match the snapshot (including goals), otherwise 409.
Missing/invalid saved files return 503. Unknown mode values return 422.
The UI provides five local saved scenarios even when the backend is stopped.
All are prewritten synthetic examples, not captured live responses.

## Configuration

- `ANTHROPIC_API_KEY`, `INVESTADVISOR_MODEL`: backend-only credentials and an
  explicitly available model. `LLM_PROVIDER=anthropic` is the only supported provider.
- `ANTHROPIC_WORKSPACE_ID`: required when the API key is not scoped to a workspace;
  sends the official `anthropic-workspace-id` header. Leave blank for a scoped key.
- `LLM_TIMEOUT=30`: SDK timeout in seconds per request; finite and positive.
- `LLM_FAKE=0`: leave at zero for a real assessment. `1` returns generic synthetic
  client JSON, which is deliberately not accepted as a domain analysis. It is not
  a runnable six-call fake workflow; use saved demo or the offline tests instead.
- `ASSESS_CONTEXT_PATH=data/poloniny-context.json`: the supplied Poloniny records
  and dated official sources, with explicit unknowns (see [data/README.md](../data/README.md)).
  Rejects unknown/duplicate source IDs and invalid notes before model calls.
- `ASSESS_SAVED_REPORT_PATH=examples/report.json`: saved fallback snapshot.
- Relative paths resolve from the repository root; paths are never browser input.
- `backend/.env` then root `.env` are loaded; process variables take precedence.
  Restart after file edits. Never put API keys in frontend configuration.
- `VITE_ASSESS_TIMEOUT_MS=360000`: browser wait, configurable for slower provider
  calls and repeats. Vite proxies the API in development; direct cross-origin
  hosting requires deliberate CORS configuration and is outside this local demo.

## Verification

Run `.venv/bin/python -m pytest -q` (Windows: `.\.venv\Scripts\python.exe -m pytest -q`).
Runner tests isolate scheduling/retries; `test_integration.py` exercises production
adapters and the real SDK with only HTTP mocked. Real provider transports are
blocked. Existing checks also cover SDK serialization, Unicode, no tool parameters,
configuration, errors, missing inputs and explicit saved-mode behavior.

The previous single-round implementation followed stale #13 wording. Integration
now follows the agreed README/AGENTS plan: one technical retry and up to two full
MODIFY/REJECT repeats. A real baseline has now passed through the running UI and native backend client;
see [rehearsal.md](rehearsal.md) for the check and its limits.
