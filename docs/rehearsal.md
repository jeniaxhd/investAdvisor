> Current behavior: [Scored recommendation](scoring.md) supersedes the earlier full-repeat and unscored outcome rules below. Historical rehearsal results do not validate the new scoring flow.

# Short demo rehearsal

## Ready without credentials

Run the two terminals and six-step saved walkthrough in [README](../README.md).
Saved reports contain synthetic context and illustrative comparables. Live mode
uses the prepared Poloniny pack with real source records and three manual
comparables. Neither establishes parking demand, parcel permits or project success.
The warning fixture's 25% growth claim is deliberately unsupported. Judge and
recommendation responses in that scenario are prewritten, not proof of model quality.

The offline suite drives the production endpoint and all six production stages
through the real SDK with mocked provider HTTP. It proves concurrency, order,
request construction, retries, budget gaps and bounded repeats. The UI tests check
saved mode and visible error/fallback behavior. No provider account is required.

## Real-model walkthrough

1. Put `ANTHROPIC_API_KEY` and an available `INVESTADVISOR_MODEL` in `backend/.env`;
   set `ANTHROPIC_WORKSPACE_ID` too if the key is not workspace-scoped; keep `LLM_FAKE=0`. Restart backend and open the local UI via Vite.
2. Choose the baseline, switch to **Naživo**, and assess. Check four readable
   Slovak cards, a real Judge review, one recommendation, and €30,000 gap.
   `analysis_rounds` can be 1–3: MODIFY/REJECT repeats with fixed original inputs.
   Do not promise a positive investment outcome.
3. Change only available budget from €90,000 to €30,000 and reassess. The supplied
   gap must be €90,000. Wording/outcome may vary; look for clear assumptions,
   unknowns and citations drawn only from the prepared pack. Comparable grants
   must not become full costs; no invented ROI or confirmed permissions/funding.
4. Leave budget blank and assess: available budget/gap remain unknown. Check the
   model acknowledges absent evidence instead of manufacturing observations.
5. If Judge flags unsupported claims or contradictions, verify the recommendation
   addresses them. The saved warning scenario demonstrates the UI; mocked tests
   verify plumbing. Neither establishes whether real Claude will detect a claim.
6. If connectivity/provider fails, show the readable error or unavailable component.
   Unavailable Judge must imply insufficient evidence. Select **Uložené demo**
   explicitly, restore the baseline and continue the presentation.

## Completed check — 14 November 2026

- Started Vite on `127.0.0.1:5173` and Uvicorn on `127.0.0.1:8000`; health and the
  frontend's saved-mode API proxy returned HTTP 200.
- Submitted the prefilled baseline from Chrome in **Naživo** mode using the real
  `claude-sonnet-4-6` model and native backend SDK transport. No responses were mocked.
- `/assess` returned HTTP 200. The browser displayed four available Slovak analyst
  cards, an available Judge with WARN / REJECT, the final REJECT recommendation,
  three completed rounds and the unchanged €120,000 / €90,000 / €30,000 figures.
- Missing parking-demand measurements, parcel/permission checks and operating
  inputs were visibly called out. No numerical ROI was presented. This verifies
  the workflow, not every model claim or a real project's feasibility.
- Lower/unknown budgets, the unsupported-claim fixture, failures and retry limits
  are covered by automated tests; their additional live manual checks remain optional.
- The replacement key is workspace-scoped and worked without a workspace header.
  Leave `ANTHROPIC_WORKSPACE_ID` empty for a scoped key. An incorrect explicit ID
  returns 404; unscoped keys still require their correct workspace ID.
- Credentials remain in ignored `backend/.env`; none are stored in this record.

Keep a negative result negative; do not change facts or retry until the tool
approves the project.
