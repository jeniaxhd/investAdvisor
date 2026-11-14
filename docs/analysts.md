# Four live analyst functions — issue #6

`investadvisor/analysts.py` implements `analyze_demand`, `analyze_location`,
`analyze_economics` and `analyze_budget`. `ANALYSTS` maps the four lowercase roles
to those functions in report order. They reuse the Slovak-output prompts and
`AnalystResult` contract from #3.

Each function makes exactly one awaited `call_llm(system_prompt, payload)` call.
All four receive the complete original proposal, prepared context (including all
manual comparables), backend budget figures and optional previous `JudgeReview`.
Only the system prompt differs. No analyst reads another analyst's result.

## What data do we feed the analysts?

The same ordinary JSON payload goes to all four calls. The prompts in
`shared/prompts.py` tell each role which fields to prioritize; no separate data
pipeline or model tools are needed.

| Payload field | Contents | Origin |
| --- | --- | --- |
| `proposal` | Description, location, estimated cost, available budget, currency, goals; capacity can be stated in the description | Current form input |
| `context.region_summary` | Brief regional context relevant to this proposal | Prepared local JSON |
| `context.demand_notes` | Visitor need, seasonality, occupancy/overflow, alternatives and the observation's site/period where available | Prepared local JSON |
| `context.location_environment_notes` | Access, trails/services, facilities, ownership, permits and environmental constraints, including explicit unknowns | Prepared local JSON |
| `context.cost_notes` | What the capital estimate includes; operating/maintenance costs, operator and benefit/revenue assumptions if known | Prepared local JSON |
| `context.funding_notes` | Budget status, committed versus possible funding, grant conditions and exclusions | Prepared local JSON |
| `context.similar_projects` | About three manually selected projects: description, location, amount, currency, and whether the amount is a total cost or a grant | Prepared local JSON |
| `context.sources` | Source IDs, titles and optional URLs; actual supporting facts must be in the notes/project text | Prepared local JSON |
| `budget_figures` | Current cost, budget, currency and backend-computed gap; missing amounts remain null | Backend before model calls |
| `judge_feedback` | Null initially, previous Judge review on a full repeat | Runner |

Each note/project carries `kind: observed/assumed/synthetic` and `source_ids`.
The models do not open source links, fetch datasets or search for comparables.
Current form money and backend figures take precedence over stale narrative notes.

| Role | Main decision | Most useful prepared evidence |
| --- | --- | --- |
| Demand | Is there need for this facility and scale? | Site/season observations, existing capacity/alternatives, visitor problem |
| Location | Does the site fit, and which site constraints remain? | Access, parcel/site detail, facilities, ownership, environmental/permit notes |
| Economics | Do benefits justify investment and ongoing operation? | Cost scope, maintenance/operator, demand, supplied income or public benefits |
| Budget | Can the entered proposal fit the available funding? | Cost/budget/gap, funding commitment and conditions |

### Prepared live context

The default live input is now `data/poloniny-context.json`, documented in
[data/README.md](../data/README.md). It uses relevant uploaded Poloniny records,
dated PSK facts and real comparables. Uploaded-layer periods, parcel feasibility,
parking occupancy and operating costs remain unknown; proposal money is synthetic.
No raw GeoJSON, contacts, extra retrieval or model tools are introduced. An existing
`ASSESS_CONTEXT_PATH=examples/context.json` override must be changed to select it.

### What is actually in the synthetic saved example?

`examples/proposal.json` describes a hypothetical Poloniny trailhead parking
project costing **EUR 120,000** with **EUR 90,000** available. The backend gap is
**EUR 30,000**. No capacity or actual parcel is specified.

`examples/context.json` is a contract/demo fixture: **demand_notes is empty**,
road access is only assumed, ownership/permits/environmental conditions are
unverified, operating costs are absent, and no additional grant is promised.
All three comparables are fictional: a EUR 100,000 total-cost parking example,
a EUR 40,000 grant-only information point, and a trailhead example with no amount.
Its only source is `demo-scenario`, with no external URL. These are not real
local observations or historical project records.

That input supports a negative Budget verdict for the current funding scenario.
Demand should remain unknown; the other roles should report useful partial
findings and unknowns rather than invent feasibility, economic returns or permits.
These are expected interpretations, not evidence of a live model evaluation.

### Smallest useful prepared pack for the parking demonstration

Keep the existing schema. Replace the fixture with #20's prepared local context,
or select that context in the runner when integrated. For one site, a few concise
notes are enough:

- Demand: one site/season-specific observation about parking use or overflow and
  existing alternatives. Put the observation period and scope in the note text.
- Location: a site description and known road/trail access, plus explicit known
  or unknown ownership, permit and environmental conditions.
- Economics: the supplied capital-cost scope, a maintenance/operator note and
  the intended public benefit; include income only if supplied.
- Budget: what the entered available budget represents and any funding conditions.
- Comparables: about three selected descriptions with their actual amount type;
  include outcomes only when the supplied material documents them.

If observations are unavailable for the hackathon, explicit synthetic scenario
notes are acceptable; keep that label in the analysis. Do not turn fictional data
into observed notes, require live integrations, or invent numbers to fill gaps.
This checklist describes useful inputs, not additional backend validation rules.

## Prompt decision rules

Each prompt gives one decision question, relevant evidence, role boundaries and
concrete verdict criteria. Findings connect a supplied fact to a municipal decision;
missing-data items name the next confirmation that could change it. Public benefit
can matter without ticket revenue. Unknown demand differs from demonstrated lack
of demand; unknown permits differ from a documented prohibition. A known budget
gap remains a negative funding result even when other evidence is incomplete.

The four prompts retain the existing `AnalystResult` schema, Slovak text, tool-free
calls and bounded-repeat behavior. Source-backed findings cite supplied IDs inline;
proposal/budget findings name their input fields rather than borrowing unrelated
citations. Assumed/synthetic conclusions must be labeled as scenario assessments.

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

The real client is `backend/llm_client.py` from #2. The `/assess` runner remains
#13 work; this change does not add a second SDK client or claim an end-to-end live
assessment is available yet.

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
