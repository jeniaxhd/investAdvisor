> Current behavior: [Scored recommendation](scoring.md) supersedes the earlier full-repeat and unscored outcome rules below. Historical rehearsal results do not validate the new scoring flow.

# Shared contracts and four analyst prompts — issue #3

This is the implementation handoff for #6 (analysts), #8 (UI), #11 (Judge and
recommendation), #13 (runner) and #20 (prepared data). Only contracts, prompts and
fixtures are implemented here; there are no model calls or runner in this change.

## Files and local check

- `shared/contracts.py`: Pydantic v2 models and small validation helpers.
- `shared/prompts.py`: `ANALYST_PROMPTS[role]`, including the common output schema.
- `examples/proposal.json` and `examples/context.json`: independent input examples.
- `examples/report.json`: complete, saved, synthetic report after two full repeats.
- `examples/report-missing-data.json`: unknown budget remains null, not zero.
- `examples/report-unavailable.json`: analyst failure and unavailable Judge.
- `examples/report-judge-warning.json`: #11's synthetic unsupported-claim example, with a visible Judge issue addressed by the recommendation. See [review.md](review.md) for the implemented functions and local output constraints.

From the repository root, with Python 3.10+ and Pydantic v2:

```sh
python3 -m pip install -r requirements-contracts.txt
python3 -m unittest discover -s tests -v
```

The fixtures can be read directly by the UI without Python or a provider key.
**All fixture projects, costs and local notes are illustrative.** The named region
is context for the scenario, not evidence of actual parking conditions. #20 must
supply any real observations and historical projects. Keep `mode: saved_demo` and
visibly label the UI **Saved demo** (`Uložené demo`); these are not captured live runs.

## Wire shapes

JSON field names and enums are English. All user-facing generated text is Slovak.
Source IDs and source titles/URLs are retained as supplied. Unknown numeric inputs
are explicit `null`; an empty list means no supplied entries. Money is a finite,
nonnegative JSON number; currency is an explicit three-uppercase-letter code. One
proposal uses one currency; no automatic currency conversion.

| Model | Fields |
| --- | --- |
| Proposal | description, location, estimated_cost, available_budget, currency, goals[] (optional) |
| ContextNote | text, kind (`observed/assumed/synthetic`), source_ids[] |
| Source | id, title, url (nullable; do not invent a URL) |
| SimilarProject | ContextNote fields plus title, location, amount (nullable), amount_type (`total_cost/grant/unknown`), currency (nullable if amount is unknown) |
| PreparedContext | region_summary (ContextNote), demand_notes[], location_environment_notes[], cost_notes[], funding_notes[], similar_projects[], sources[] |
| BudgetFigures | estimated_cost, available_budget, budget_gap, currency |
| AnalystResult | role, availability, error, summary, verdict, key_points[], assumptions[], missing_data[], source_ids[] |
| JudgeIssue | role (`demand/location/economics/budget/all`), severity (`warning/error`), message |
| JudgeReview | availability, error, status, project_outcome, issues[], summary, limitations[] |
| Recommendation | outcome, rationale[], changes_or_next_steps[], limitations[] |
| Report | proposal, context, results[4], judge_review, recommendation, budget_figures, mode, analysis_rounds |

Roles: `demand/location/economics/budget`. Verdicts: `positive/mixed/negative/unknown`.
Availability: `ok/unavailable`; `error` is null on success. An unavailable analyst
has `verdict: unknown`, an error and no claimed findings or citations. Backend code
constructs that placeholder after the technical retry is exhausted.

An observed note needs a source ID. PreparedContext checks source uniqueness and
all note references. Call `validate_source_ids(result, context)` immediately after
parsing each analyst; Report repeats that check at assembly. This checks reference
existence only; Judge checks whether the supplied source text supports a claim.
An unsupported claim using a valid ID is still unsupported.

`status` is Judge's **quality/evidence review**: `PASS/WARN/INSUFFICIENT_EVIDENCE`.
`project_outcome` is Judge's **assessment of the project**:
`SUPPORT/MODIFY/REJECT/INSUFFICIENT_EVIDENCE`. These are separate axes: a faithful
analysis can PASS while recommending rejection of an unaffordable project.
Recommendation uses the same four outcome values. Judge's two prompts are owned
by #11; this issue supplies their output contracts and behavior requirements only.

## Input payload for each analyst

```python
from shared.contracts import AnalystResult, validate_source_ids
from shared.prompts import ANALYST_PROMPTS

payload = {
    "proposal": proposal.model_dump(mode="json"),
    "context": context.model_dump(mode="json"),
    "budget_figures": figures.model_dump(mode="json"),
    "judge_feedback": None,  # previous JudgeReview JSON on a full repeat
}
# #6 supplies: response = await call_llm(ANALYST_PROMPTS[role], payload)
# Parse response JSON with AnalystResult; require result.role == requested role.
# Then call validate_source_ids(result, context).
```

The system prompts are ordinary text, with a JSON schema included as text. There
are no tool definitions or provider-specific tool-calling schema. #6 supplies plain
messages to #2's wrapper. All four analysts receive identical inputs except their
system prompt and expected role. An analyst returns unknown only if missing data
prevents assessment of its own main question; unrelated omissions do not invalidate
useful findings. Assumed/synthetic inputs remain labeled in assumptions[].

#13 computes the gap before calls: `max(0, estimated_cost - available_budget)`.
Use decimal arithmetic for currency inputs, then serialize a JSON number. If either
input is null, gap is null. BudgetFigures validates this relationship and Report
checks cost/budget/currency against the original proposal. It never supplies new
estimates. #20's narrative cost/funding notes must agree with editable proposal
fields; when a user edits the form, proposal and budget_figures are the authoritative
scenario inputs. Historical amounts retain their original cost/grant meaning.

## Agreed bounded retry behavior

1. Run four analysts concurrently. For a timeout, provider error, invalid JSON or
   failed result validation (including wrong role/unknown source ID), retry **only
   that analyst once**, using the same input. On the second failure create its
   unavailable placeholder. Disable SDK-level automatic retries so attempts stay
   within this stated bound. Do not retry missing credentials/invalid configuration.
2. Judge reviews all four outcomes, including unavailable placeholders, and the
   original proposal/context/backend figures. For #11 its payload is those inputs
   plus `results`. It must not invent evidence or treat repeats as new evidence.
3. If the available Judge's `project_outcome` is **MODIFY or REJECT**, rerun **all
   four analysts** with that JudgeReview as `judge_feedback`, then run Judge again.
   Allow **two full repeats** (three rounds total). This triggers on project outcome,
   not merely on quality status. Each newly invoked analyst has the same one-retry
   technical allowance. Preserve the original proposal, context and budget figures.
4. SUPPORT or INSUFFICIENT_EVIDENCE does not trigger a full repeat. If Judge is
   unavailable, stop repeating, label the review unavailable and produce the final
   INSUFFICIENT_EVIDENCE result in ordinary backend code; do not pretend review passed.
5. After stopping, one recommendation reads original inputs, final four results and
   final JudgeReview. Preserve unresolved problems and actual evidence gaps. The
   exhausted repeat limit never changes a negative result into approval. If the
   recommendation call fails, return a readable error or explicitly labeled saved
   fallback; never mislabel a saved report as live.

Normal run: **6 calls**. One full repeat: **11**. Two: **16**, excluding analyst
technical retries. Judge is called once per round and is not automatically retried.
`analysis_rounds` counts full analyst rounds (1–3), not individual technical attempts.
Report stores only final results/review and the count, with no revision history.
A failure of one analyst alone does not restart successful siblings; if Judge later
returns MODIFY/REJECT, the explicit full-round rule still applies.

#13 owns the async loop/retry implementation; #11 owns judging and recommendation;
#8 shows final findings, errors, assumptions, sources and round count. This is a
bounded demo loop in plain async Python, not an agent or workflow framework.
