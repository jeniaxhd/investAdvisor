# InvestAdvisor — project context for contributors and AI agents

Updated: 14 November 2026. Repository: [jeniaxhd/investAdvisor](https://github.com/jeniaxhd/investAdvisor).

## Read this first

InvestAdvisor is a hackathon prototype that helps a municipality or regional planner assess a proposed tourism investment. It combines local evidence, geographic analysis, comparable historical projects and explicit financial calculations into a justified recommendation that a person can review.

**Build one complete, understandable demo first.** The initial example is a trailhead-parking proposal in the Prešov / Poloniny region; project type and territory should remain configurable. Prefer small local datasets, cached maps and fixtures over additional services. This is an investment-assessment assistant; a full digital twin, trained forecasting model and portfolio optimizer are outside the MVP.

This document describes the intended product and implementation plan. At the time of this documentation commit, the repository contained planning issues but no application files. Planned components below must not be described as implemented. The [roadmap (#1)](https://github.com/jeniaxhd/investAdvisor/issues/1) and linked issues contain detailed acceptance criteria.

## User, input and useful output

The primary user is a municipality / PSK regional planner deciding whether to support, modify or reject a tourism-infrastructure proposal. The system should explain what supports the decision, what remains uncertain and which changes or data checks would help.

A proposal supplies project description/type, location or footprint, estimated scope/capacity, estimated cost, available budget and currency, deadlines, goals, and mandatory constraints or exclusions. Preserve these original inputs as shared context for every relevant agent. Unknown values are allowed and must remain visible; request clarification when a genuinely essential input is missing.

The report contains:

- A recommendation: **SUPPORT / MODIFY / REJECT**, or **INSUFFICIENT EVIDENCE** where a defensible conclusion is unavailable.
- Demand, location, environmental/legal, economic and budget findings.
- Explicit calculations, comparable projects, supporting sources, assumptions and missing data.
- Proposed scope/location/budget adjustments and unresolved review findings.
- A clear handoff to a human, who makes the actual investment decision.

A negative assessment is a valid result. Do not keep revising a proposal until it becomes positive.

## Workflow and diagram

The current editable diagram is [parallel-workflow.drawio](docs/diagrams/parallel-workflow.drawio), based on the supplied [final_not_really.drawio](docs/diagrams/final_not_really.drawio).

**Four analysis branches run together:** Demand, Geospatial (including environmental/legal screening), Economics and Budget. Recommendation joins their results, reconciles assumptions and calls Python to recalculate economics and then budget fit from the same ledger. There are no separate preparation/finalization agents or workflow stages.

```mermaid
flowchart TD
    Proposal["Proposal and shared constraints"] --> Prepare["Validate inputs and evidence"]
    Sources["Local data, maps and historical projects"] --> Prepare
    Prepare --> Retrieve["Retrieve 3–5 comparable projects"]
    Retrieve --> Dispatch["Analysis dispatcher"]
    Dispatch --> Demand["Demand"]
    Dispatch --> Geo["Geospatial, environmental and legal"]
    Dispatch --> Economics["Economics"]
    Dispatch --> Budget["Budget and funding"]
    Demand --> Recommend["Recommendation: reconcile and recalculate"]
    Geo --> Recommend
    Economics --> Recommend
    Budget --> Recommend
    Recommend --> Review["Code checks and LLM Judge"]
    Retrieve -.-> Review
    Search["Independent comparable search"] -.-> Review
    Review --> Decision{"Correctable issues and rounds < 2?"}
    Decision -->|Yes| Revise["Revise affected modules and dependents"]
    Revise --> Dispatch
    Decision -->|No| Report["Report with unresolved limitations"]
    Report --> Human["Human decision"]
```

Every branch uses the original proposal, shared evidence and relevant startup comparables. Economics returns a sourced cost ledger and explicit scenario assumptions. Budget returns committed/potential funding, dates and affordability against the supplied estimate, labeled as an initial assessment. These are complete branch outputs; their numbers are not the authoritative final cross-domain conclusion.

Recommendation owns the small reconciliation step (#11): select supported demand/cost/constraint assumptions, record conflicts, call the reusable economic calculator (#9), then call the budget calculator (#10) on that exact recalculated ledger. For example, if Economics assumes 10,000 visitors but Demand supports 3,000, recalculate supported revenue/benefits at 3,000; do not merely merge the prose. The final report retains all four branch findings plus the reconciled calculations and input versions. No unsupported demand means no invented return.

Environmental/legal work (#8) is a separately developable tool/module inside Geospatial (#7), not a fifth top-level LLM. Its evidence, blockers and unknowns remain explicit in the combined result and report.

The Judge receives the actual recommendation, reconciled ledger, budget fit, original branch evidence and pinned comparables, with independent retrieval access. Code checks run on the same reconciled version. Keep **maximum two quality-revision rounds**; transport retries are separate. Rerun flagged modules and actual consumers, then Recommendation/recalculation and review. A demand change need not repeat independent cost or funding research, but it must invalidate demand-dependent calculations. A negative investment finding is a valid report.

Use a few asynchronous calls and typed local state. No distributed scheduler or additional phase machinery is needed.

## Agent roles and dependencies

| Role | Responsibility | Inputs |
|---|---|---|
| Demand | Visitation, seasonality, supply and supported demand assumptions | Proposal, relevant observations and comparables |
| Geospatial | Access, facilities, infrastructure gaps and environmental/legal screening | Proposal geometry, GIS/OSM, #8 screening tools and official evidence |
| Economics | Sourced CAPEX/OPEX ledger, scenario assumptions and reusable economic calculator | Proposal and relevant cost comparables; does not wait for other branches |
| Budget | Funding commitments, eligibility uncertainties, deadlines and reusable affordability calculator | Original budget/estimate and funding evidence; does not wait for Economics |
| Recommendation | Reconcile all four findings, call economics then budget calculators, assemble report | Four branch results, original constraints and pinned comparables |
| Reviewer / Judge | Check calculations, evidence, consistency and specific corrections | Actual recommendation and reconciled calculations, original results and independent retrieval |

All **six LLM roles** have common internet search/page-reading tools with evidence capture. Environmental/legal tools are available within Geospatial. Workflow code dispatches and joins; no extra manager LLM is required.

## Similar-project vector search is part of the MVP

See [#20](https://github.com/jeniaxhd/investAdvisor/issues/20). Use a small canonical historical tourism-project catalog, such as the tourism-filtered ITMS / partnership export.

- Embed project descriptions with a multilingual model supporting Slovak and English. Combine semantic search with simple metadata filtering/reranking by geography, project type, date, scale and compatible cost definitions.
- Expose `find_similar_projects(proposal, filters, top_k)`; return approximately **3–5** useful comparisons, source IDs, why they match, important differences and missing fields.
- Retrieve after proposal validation and **before the first specialist calls**. Pin the bundle in assessment state, give each initial agent relevant context, and make relevant comparisons available to Economics and Recommendation.
- Give the Judge the pinned bundle and independent retrieval access so it can find omitted alternatives or challenge a misleading analogy.
- Reuse retrieval while the proposal and index version are unchanged. Refresh it when relevant inputs or the corpus change.
- A local index and a small reproducible fixture are enough. No mandatory hosted vector database.
- Missing index or no reliable matches is a visible evidence gap; it must not fabricate projects or stop the remaining assessment.

Historical funding is evidence about a project record, not proof of tourism growth, profitability or success. Deduplicate financing rows. Preserve the distinction between grant amount, contracted funding, total project cost and actual expenditure; record currency and price year. Similarity scores are not probabilities of success.

## Data and its limits

| Source | Intended use | Important limit |
|---|---|---|
| PSK tourism GIS / GeoJSON layers | Routes, attractions, infrastructure and regional context | Challenge materials describe 25 layers; inspect actual files, fields and dates before relying on coverage |
| Eco-Counter | Local demand patterns and seasonality | Materials describe four points and daily observations for 11/2021–11/2026; actual usable raw files and gaps still need verification |
| OSM and cached road/path graphs | Nearby facilities and walking/driving accessibility | Route geometry and facility presence do not measure popularity; missing map features do not prove real-world absence |
| Historical tourism projects / ITMS / partnership export | Comparable interventions and cost context | Financial fields and duplicate funding rows need normalization; outcomes may be unknown |
| Official environmental/legal documents and layers | Screening for constraints and requirements | A spatial overlap alone does not establish a final legal prohibition or permission |
| Small local JSON/CSV fixtures | Reproducible demo and missing-input scenarios | Clearly label synthetic values; they cannot support a real-world factual conclusion |

The four counter locations described in the challenge are Cesta Ruské – Runina, Pod Starinou, Stakčín and Vodná nádrž Starina. Counts are measurements at particular points, not total regional visitors or automatically unique people. Distinguish missing data from zero and check dates, units and geographic relevance.

### Latest decision on Strava and route popularity

The latest hackathon decision in [#7](https://github.com/jeniaxhd/investAdvisor/issues/7) is to **skip a Strava Metro integration for the demo**. Do not build a connector, approval workflow, export pipeline or mock Metro service.

Use OSM context plus, if helpful, **3–5 small independently sourced or explicitly synthetic route-activity records**. Each record should identify place/route, observation date, metric/unit, value, source and observed/synthetic/unknown status. Do not invent popularity from OSM geometry or transfer Tatras observations to a Poloniny example.

Strava remains a possible later source. Its availability for this geography and intended AI use is not established for the demo; actual Strava data or derived excerpts/aggregates must not enter prompts, embeddings or shared agent context under the current project decision. This does not block historical-project vector search.

## State, calculations and review

Use shared typed state rather than passing only prose summaries. Preserve:

- The original proposal, goals, constraints and source snapshots.
- An evidence registry with stable IDs, source URL/file/row, publisher, retrieval time, observation period and geographic coverage.
- Metrics with values, units, currency where relevant, period, geography, evidence IDs and observed/calculated/assumed classification.
- Every branch result: findings, metrics/calculations, sources, assumptions, uncertainty, missing data, blockers and completion status; reconciled calculations are stored separately with their exact branch input versions.
- The comparable-project bundle/index version, step input versions, revision counter and history.

Python tools perform numerical and GIS calculations; LLMs explain findings. Keep financial cash flows separate from societal benefits. MVP uncertainty handling is transparent assumptions plus deterministic sensitivity analysis.

The quality gate combines code checks (arithmetic, units, budget, evidence references and constraints) with LLM review (consistency, evidence quality and unsupported claims). Findings identify the responsible module and concrete correction.

Rerun only affected modules and actual consumers. A changed Demand result invalidates Recommendation's demand-dependent economics, budget fit and review; independent cost/funding research and unchanged GIS findings remain reusable. Funding-only changes require budget recalculation and a new recommendation/review. If a change requires fresh domain evidence, rerun the corresponding specialist as well. Review must use matching result versions. Limit quality correction to **two rounds**, independently of network retries; preserve unresolved defects in the report.

## Planned stack and scope

- **Backend:** Python, FastAPI, Pydantic and Microsoft Agent Framework, with explicit workflow orchestration.
- **Frontend:** React and TypeScript; proposal form, analysis progress and evidence-linked report.
- **Spatial tools:** GeoPandas/Shapely and cached OSMnx/NetworkX data.
- **Retrieval:** a small multilingual embedding index plus metadata; local/offline mode is sufficient.
- **Runtime:** one-machine demo with environment-based provider configuration and reproducible fixtures. Redis, Celery, Kubernetes and cloud deployment are not prerequisites.
- **Later:** Monte Carlo (#17, stretch), validated XGBoost/LightGBM demand forecasting (#18) and OR-Tools portfolio optimization (#19). These must not block the P0 demo.

No runnable setup commands or locked library versions exist in this documentation-only baseline. Add verified instructions when implementing #2 rather than inventing commands here.

## Implementation map

All linked implementation issues were open when this context was prepared. #2, #3 and all thirteen component tasks #4–#15/#20 can start now. Work uses small local fixtures/adapters while #3 formalizes shared schemas; #16 verifies every real component and final schema. Native blocker removal is complete for ten components; old #3 links on #4/#5/#9 still need metadata synchronization following interrupted browser access. These are not restrictions on starting independent work.

| Area | Issues |
|---|---|
| Roadmap and priorities | [#1](https://github.com/jeniaxhd/investAdvisor/issues/1) |
| Backend foundation and shared contracts | [#2](https://github.com/jeniaxhd/investAdvisor/issues/2), [#3](https://github.com/jeniaxhd/investAdvisor/issues/3) |
| Regional evidence and internet tools | [#4](https://github.com/jeniaxhd/investAdvisor/issues/4), [#5](https://github.com/jeniaxhd/investAdvisor/issues/5) |
| Demand, Geospatial and its environmental/legal module | [#6](https://github.com/jeniaxhd/investAdvisor/issues/6), [#7](https://github.com/jeniaxhd/investAdvisor/issues/7), [#8](https://github.com/jeniaxhd/investAdvisor/issues/8) |
| Economics and budget | [#9](https://github.com/jeniaxhd/investAdvisor/issues/9), [#10](https://github.com/jeniaxhd/investAdvisor/issues/10) |
| Recommendation and quality review | [#11](https://github.com/jeniaxhd/investAdvisor/issues/11), [#12](https://github.com/jeniaxhd/investAdvisor/issues/12) |
| Workflow, API and frontend | [#13](https://github.com/jeniaxhd/investAdvisor/issues/13), [#14](https://github.com/jeniaxhd/investAdvisor/issues/14), [#15](https://github.com/jeniaxhd/investAdvisor/issues/15) |
| Integrated scenarios and demo | [#16](https://github.com/jeniaxhd/investAdvisor/issues/16) |
| Comparable-project retrieval | [#20](https://github.com/jeniaxhd/investAdvisor/issues/20) |
| Stretch / post-MVP | [#17](https://github.com/jeniaxhd/investAdvisor/issues/17), [#18](https://github.com/jeniaxhd/investAdvisor/issues/18), [#19](https://github.com/jeniaxhd/investAdvisor/issues/19) |

### Parallel development and accountable owners

Start #2, #3 and all thirteen component tasks #4–#15/#20 together. Agree small field/function/API examples while work proceeds; use a minimal local JSON fixture or stub adapter if the producer/shared model is not ready. #3 publishes examples incrementally and owns final shared types. Component acceptance uses the agreed interface plus meaningful fixtures; #16 verifies final schema compatibility and real producer wiring.

| Owner | MVP tasks | Start together / handoff |
|---|---|---|
| @strongsasha | #2 backend, #4 data, #6 Demand, #10 Budget | Start data, Demand and Budget on small fixtures alongside backend setup |
| @bodikqq | #3 contracts, #5 web tools, #12 Judge/checks, #13 workflow | Publish minimal examples incrementally; tools, reviewer and fake-agent workflow start alongside contracts |
| @jeniaxhd | #20 retrieval, #7 Geospatial, #9 Economics | Start retrieval on a canonical fixture; GIS and Economics use shared fixtures |
| @hullss | #8 environmental/legal tools, #11 reconciliation/report, #14 API, #15 UI, #16 integration | Separate module/fixtures first; API and UI use agreed request/event/report examples |

One person works through their own queue; these are parallel team tracks, not a requirement for one person to implement several tasks simultaneously. Existing assignees are retained. @hullss and @jeniaxhd agree the #8/#7 tool boundary; @hullss consumes #9/#10 calculator contracts in #11. @bodikqq owns shared schemas/workflow; contributors avoid editing those files concurrently.

#16 is the final integration gate for #2–#15 and #20. It wires real producers, verifies startup retrieval and four-way execution, reconciled financial consistency, targeted revisions, API/UI and one complete demo. Component tests may use fixtures; the integrated live path cannot substitute fake results for real outputs.

Progress shows validation/retrieval, four analyses, reconciliation, review/revisions and completion. Initial economic/budget estimates are labeled; final figures come from reconciled calculations. No fabricated percentage is needed.

Post-MVP: @jeniaxhd owns #17 Monte Carlo and #19 portfolio optimization; @strongsasha owns #18 demand forecasting. These do not block #16.

## Source notes

This summary is grounded in the repository's issue bodies (#1–#20), the supplied `final_not_really.drawio`, and the project's data-expert brief based on the challenge PDFs. The drawing is a design artifact, not evidence that its modules exist. Dataset descriptions from challenge materials are availability claims to verify against actual files, not a statement that ingestion is complete.
