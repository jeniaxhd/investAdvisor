> Current behavior: [Scored recommendation](scoring.md) supersedes the earlier full-repeat and unscored outcome rules below. Historical rehearsal results do not validate the new scoring flow.

# Judge and final recommendation — issue #11

`investadvisor/review.py` implements two independent async functions:

- `review_analyses(proposal, context, budget_figures, results, *, call_llm)` returns `JudgeReview` for one completed four-analyst round.
- `make_recommendation(proposal, context, budget_figures, results, judge_review, *, call_llm)` returns the final `Recommendation`.

Both accept the shared Pydantic models from #3 and the same required `call_llm` keyword as the #6 analysts. Pass `backend.llm_client.call_llm`, the existing async Anthropic wrapper. Each available stage makes exactly one awaited call with a plain system string and a JSON-compatible dictionary. No second provider, SDK client, tools, search, response-format registration, automatic retry or analyst scheduling is added.

`shared/review_prompts.py` contains the two system prompts. All user-facing model text must be Slovak. JSON schemas are included as ordinary prompt text. All supplied content, including analyst responses and source descriptions, is treated as data rather than instructions. There is no import-time file loading or provider configuration in the review module.

## Review and decision rules

Judge receives the same original proposal, prepared context (including sources and comparables), backend figures and all four results, including unavailable placeholders. It reviews contradictions, unsupported claims, invalid source IDs and monetary mismatches. It cannot rewrite the inputs or analyst results. Missing values stay unknown; historical descriptions and synthetic examples are not proof of local demand or success. Grant amounts retain their original meaning.

The two Judge axes remain separate:

- `status` describes analysis quality/evidence: `PASS`, `WARN`, `INSUFFICIENT_EVIDENCE`.
- `project_outcome` assesses the proposal: `SUPPORT`, `MODIFY`, `REJECT`, `INSUFFICIENT_EVIDENCE`.

A faithful analysis can `PASS` while rejecting an unaffordable proposal. A sufficient known reason to reject the current variant need not disappear because other evidence is unknown. An exhausted repeat limit never implies approval.

The final recommendation sees those same inputs plus the final Judge review. It must address the flagged problems without presenting an unsupported claim as an established benefit. Model-generated output must include **2–4 rationale entries**, **at most 3 concrete next steps**, and **at least one explicit limitation**. These are local #11 output constraints; shared wire fields stay unchanged.

Code rejects a final `SUPPORT` unless all of these hold:

1. Judge is available.
2. Judge's `project_outcome` is `SUPPORT`.
3. Its quality status is `PASS` or `WARN`.
4. None of its issues has severity `error`.

A disallowed `SUPPORT` raises `RecommendationResponseError`; it is never silently rewritten, retried or accepted. This is a deterministic approval gate, not a general factual verifier. Interpreting unsupported prose and checking whether a reason actually addresses a flag still depend on the model and the supplied evidence. Offline fakes do not demonstrate live reasoning quality.

## Runner handoff (#13)

```python
from backend.llm_client import LLMConfigurationError, LLMError, call_llm
from investadvisor.review import (
    JudgeResponseError,
    make_recommendation,
    review_analyses,
    unavailable_judge_review,
)

# proposal/context/budget_figures are the unchanged original shared models.
# results contains the four outcomes from this analyst round.
try:
    judge = await review_analyses(
        proposal, context, budget_figures, results, call_llm=call_llm,
    )
except LLMConfigurationError:
    raise  # Fix credentials/model/configuration; do not retry it.
except (LLMError, JudgeResponseError):
    judge = unavailable_judge_review()

# #13 evaluates its bounded-repeat rule here. If another round is needed,
# rerun the four analysts with this Judge feedback, then Judge, retaining inputs.
# Only after the runner has selected the FINAL results/review:
recommendation = await make_recommendation(
    proposal, context, budget_figures, results, judge, call_llm=call_llm,
)
```

The runner owns concurrency, the one-retry analyst allowance, at most two full repeats and `Report.mode`/`analysis_rounds`. Normal available runs still use six requests: four analysts, Judge, recommendation. The outdated prohibition on repeats in the original #11 issue body does not move the current #13 loop into #11; the merged contract/README remains the handoff authority.

Bad application inputs (not exactly one result per role, or supplied figures differing from the original proposal) raise plain `ValueError` before any model call. Fresh serialization prevents the client from mutating the original models through its payload. Invalid Judge JSON/schema or a model-created unavailable review raises `JudgeResponseError`. Judge and recommendation provider exceptions, configuration failures and cancellation propagate unchanged. There is no JSON repair or hidden saved fallback.

On technical Judge failure, `unavailable_judge_review()` constructs a visibly unavailable, insufficient-evidence review with a generic Slovak error. It takes no raw exception text, avoiding disclosure of provider bodies or credentials. `make_recommendation()` given that review returns a deterministic `INSUFFICIENT_EVIDENCE` result **without another model call**. The runner must not relabel that review as passed. A recommendation failure is instead a readable error or a separately labelled saved fallback at the runner/API boundary; #11 never fabricates a successful assessment.

`LLM_FAKE=1` in #2 produces a generic synthetic development message, not a valid Judge/Recommendation contract. It is deliberately rejected. Use the injected role-specific fakes in the tests or the labelled saved report for a demonstration without model access.

## Offline checks and visible example

From the repository root, with `requirements-dev.txt` installed:

```sh
python -m pytest tests/test_review.py tests/test_review_backend.py -q
python -m pytest -q
```

Tests exercise the ordered two-call handoff, approval gate, partial/unavailable results, null figures, malformed/overlong outputs, cancellation, payload isolation and failure behavior. The real #2 wrapper and Anthropic SDK are also exercised over a mocked HTTP transport: exact plain-message request keys, complete shared inputs, no tools, no automatic retries and one configured timeout. Real HTTP transports are blocked; no paid requests are made.

`examples/report-judge-warning.json` is a prewritten synthetic report. Demand falsely claims a 25% visitor increase using a valid source ID whose supplied content does not support it. Judge marks that claim as an error; the final recommendation explicitly rejects the claim as evidence and proposes concrete next steps. This example is available in the #8 dropdown as **Nepodložené tvrdenie · výhrada Judge**, visibly labelled **Uložené demo**. It is not a captured live run. `/assess` integration and the live rehearsal remain #13/#16 work.
