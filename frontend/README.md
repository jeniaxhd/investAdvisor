# Current place-first UI

The form asks for place, objective and available budget. It calls POST /recommend
and shows three output candidates: parking, cottage and public toilets. The user
does not choose a facility. Each output has 20 scores, analyst explanations and
reasons for acceptance/rejection; a top result recommends the highest-scoring
eligible option or says no option is currently recommended. Historical statistics
and existing comparable facilities stay visible below.

Saved scenario selection changes the evidence snapshot, not the desired facility.
Switching from the hypothetical snapshot to live resets its hypothetical request.
See [docs/scoring.md](../docs/scoring.md) for current contract and scoring policy.
The single-project integration notes below describe the legacy /assess boundary.

## Current scored report

Earlier single-project fixture: cottage in Nová Sedlica (not the active form). One scored round replaces the
older repeat loop. The report shows 20 criteria, group averages, threshold 7.00,
reasons, dated statistics and real comparable facilities. A separate accepted
saved cottage is explicitly hypothetical. See [docs/scoring.md](../docs/scoring.md).

# InvestAdvisor frontend — issue #8

Local React/TypeScript demo with a Slovak interface. The FastAPI assessment endpoint is integrated; real model execution requires backend credentials. The UI uses the shared contract in [docs/contracts.md](../docs/contracts.md).

## Run

Requires Node.js 22.18+ (Node 24 recommended) and npm.

```sh
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite (normally `http://127.0.0.1:5173`).

```sh
npm test
npm run build
```

## Presentation walkthrough

1. Leave **Uložené demo** selected. Choose the baseline example and click **Posúdiť návrh**. The UI loads `examples/report.json` directly: four cards, expandable assumptions/missing evidence, supplied €120,000 cost / €90,000 budget / €30,000 gap, final Judge quality status, separate project outcome, recommendation and three completed rounds. Repeated rounds do not imply new evidence or approval.
2. Select **Rovnaký návrh · nižší rozpočet**, then assess it. This fixed UI-only variation keeps the same context and cost, changes the supplied budget to €30,000 and shows a €90,000 gap. Its saved assessment rejects the proposal as funded. It does not generate a new report from edited inputs.
3. Select **Nedostupný Judge · chybový príklad**. `examples/report-unavailable.json` shows an unavailable Demand analyst and Judge, including their errors. The recommendation is `INSUFFICIENT_EVIDENCE`.
4. Select **Chýbajúci rozpočet · neznáme údaje**. `examples/report-missing-data.json` keeps budget and gap unknown, not zero.
5. Select **Nepodložené tvrdenie · výhrada Judge**. `examples/report-judge-warning.json` shows Demand's deliberately unsupported 25% growth claim, Judge's explicit error and a recommendation that addresses it without treating it as an established benefit. This is a prewritten synthetic failure example from #11.
6. Expand the supplied context/comparables and sources. Labels distinguish observed, assumed and synthetic notes. Comparable grant amounts remain grants, rather than total project costs. Actual source links open only when supplied; the shared synthetic source has no invented URL.
7. Edit a saved proposal. The page explains that a fixed report cannot assess new inputs. Restore the inputs or choose **Naživo**.
8. Without a backend, **Naživo** shows a readable service error with retry and an explicit return to the saved demo. It never silently substitutes a saved result.

All saved reports are **synthetic, prewritten examples**, not captured model responses, observed visitation data or the final #20 context pack. There are no verified external source links in these fixtures. The frontend does not call a model, generate an investment outcome or recalculate saved financial figures.

## Backend handoff

`src/lib/report.ts` contains the single request/validation boundary; `src/lib/types.ts` mirrors the fields rendered from `shared/contracts.py`. Tests read the actual upstream JSON examples to prevent contract drift. No API keys belong in the frontend.

- One `POST /assess`, JSON body = `Proposal` (`description`, `location`, nullable `estimated_cost`/`available_budget`, `currency`, optional `goals`).
- The form collects the available budget without a separate estimated-cost field. Live submissions send `estimated_cost: null`; saved examples retain their fixed supplied costs and financial figures.
- `Accept-Language: sk-SK` requests Slovak report content. Backend/model prompts must honour it; the frontend does not translate model text.
- Response = shared `Report`: `proposal`, `context`, `results`, `judge_review`, `recommendation`, `budget_figures`, `mode`, `analysis_rounds`.
- Roles are lowercase `demand/location/economics/budget`. `availability: ok/unavailable` and nullable `error` are respected for both analysts and Judge.
- Judge `status` describes evidence/review quality; `project_outcome` is shown separately. An unavailable Judge requires an insufficient-evidence review and recommendation. The UI does not run the backend repeat loop; it shows the final `analysis_rounds` (1–3).
- Source records come from `context.sources` (`id`, `title`, nullable `url`). Classification belongs to context notes, not source records. Only HTTP(S) links are clickable. Unknown/duplicate source references and mismatched proposal/budget inputs are rejected.
- Unknown amounts use JSON `null`, not zero. The backend supplies the cost, budget and computed gap; the frontend never invents replacement figures.
- The **returned** `mode` is always shown, including a server's explicit `saved_demo` fallback. The report's original proposal is available under **Posudzovaný návrh**.
- The browser waits for one final response, with a configurable 360-second default timeout, cancellation and manual retry. No polling, jobs, SSE, authentication or client-side automatic retries.

In development, Vite proxies `/assess` to `http://127.0.0.1:8000`. For another origin, copy `.env.example` to `.env.local`, set `VITE_API_BASE_URL`, restart Vite, and enable the frontend origin in backend CORS. Set `VITE_ASSESS_TIMEOUT_MS` to match the backend's configured bounded assessment duration. A production static deployment needs a same-origin `/assess` route or that base URL; the Vite development proxy is not part of the build.
