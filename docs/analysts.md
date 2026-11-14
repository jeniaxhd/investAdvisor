# Four live analyst functions — issue #6

`investadvisor/analysts.py` implements `analyze_demand`, `analyze_location`,
`analyze_economics` and `analyze_budget`. `ANALYSTS` maps the four lowercase roles
to those functions in report order. They reuse the Slovak-output prompts and
`AnalystResult` contract from #3.

Each function makes exactly one awaited `call_llm(system_prompt, payload)` call.
All four receive the complete original proposal, prepared context (including all
manual comparables), backend budget figures and optional previous `JudgeReview`.
Only the system prompt differs. No analyst reads another analyst's result.

## Claude client handoff (#2)

Pass the real async Claude wrapper using the required `call_llm` keyword argument.
Its type is `CallLLM = Callable[[str, dict[str, Any]], Awaitable[str]]`. It accepts
the system prompt as text and the JSON-compatible payload as a dictionary; it
returns only the model's response text, not a Claude SDK Message object or parsed
dictionary. Provider exceptions pass through unchanged.

The #2 wrapper owns the Claude SDK, server-side credentials, model selection,
timeout, response text extraction and refusal/truncation errors. It must serialize
the payload into an ordinary user message and register no tools/functions, search,
retrieval or code execution. Disable SDK automatic retries (`max_retries=0`) so
#13 can enforce the agreed one-retry allowance. This module imports no provider SDK
and does not depend on the unrelated synchronous request parser.

The real client and `/assess` runner remain #2/#13 work; this change does not add
a second SDK client or claim an end-to-end live assessment is available yet.

## Runner handoff (#13)

For a single role:

```python
from investadvisor.analysts import analyze_demand

# proposal: Proposal, context: PreparedContext, budget_figures: BudgetFigures
# call_llm: #2's configured async Claude wrapper
result = await analyze_demand(
    proposal, context, budget_figures,
    call_llm=call_llm,
    judge_feedback=None,  # previous JudgeReview on a full repeat
)
```

Use the same signature for every callable in `ANALYSTS`. #13 invokes them with
`asyncio.gather`, computes the budget gap beforehand using the shared rules, and
owns all retry scheduling and unavailable placeholders. A different cost, budget
or currency in `budget_figures` is an application input error (`ValueError`) raised
before any model call; correct it rather than retrying the model.

Responses must be a JSON object matching `AnalystResult`. Invalid JSON/schema,
wrong role, unknown source IDs or a model-created unavailable result raise
`AnalystResponseError` (a `ValueError`). There is no Markdown stripping, JSON
repair, hidden extra call or saved-response fallback. #13 may retry that analyst
once, then construct its unavailable result. Provider errors and cancellation are
not swallowed; #13 distinguishes retryable failures from missing credentials or
invalid configuration.

Negative/unknown verdicts are valid results, not technical errors. Unknown monetary
inputs remain null. Each call receives freshly serialized data, so the client
cannot mutate the original proposal, context, figures or Judge feedback through
its payload. Full repeats send the same inputs plus the previous review; these
functions never edit inputs or trigger repeats themselves.

Source validation checks that referenced IDs exist. It cannot establish whether
prose is factually supported or whether a claimed figure matches the payload.
The tool-free role prompts constrain those claims; #11's Judge reviews their
support, assumptions, contradictions and budget consistency.

## Offline verification

```sh
python3 -m pip install -r requirements-contracts.txt
python3 -m unittest discover -s tests -v
```

`tests/test_analysts.py` injects an async fake with one response per role from the
existing synthetic `examples/report.json`. Fakes exist only in tests; production
analysts always use the supplied client. The tests check identical complete
payloads, concurrent execution, Judge feedback, null budget handling, invalid
responses, source/role validation, input isolation and one-attempt error behavior.
They make no live requests, require no API key and do not verify Claude's actual
reasoning quality. Run the live rehearsal after #2/#13 are integrated.
