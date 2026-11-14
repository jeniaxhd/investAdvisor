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

The current editable diagram is [parallel-workflow.drawio](docs/diagrams/parallel-workflow.drawio). The original supplied [final_not_really.drawio](docs/diagrams/final_not_really.drawio) is retained as a historical reference.

**Start all five specialists together** after validation and a small comparable-project lookup. Economics starts with independent cost research; Budget starts with funding/timeline research. Only final conclusions wait for their required inputs.

```mermaid
flowchart TD
    Proposal["Proposal and shared goals"] --> Prepare["Validate inputs and evidence"]
    Sources["Local data, maps and historical projects"] --> Prepare
    Prepare --> Retrieve["Retrieve 3–5 comparable projects"]
    Retrieve --> Demand["Demand analysis"]
    Retrieve --> Geo["Geospatial analysis"]
    Retrieve --> Legal["Environmental and legal analysis"]
    Retrieve --> Costs["Economics: costs and assumptions"]
    Retrieve --> Funding["Budget: funding and deadlines"]
    Demand --> EconFinal["Finalize economics with all upstream results"]
    Geo --> EconFinal
    Legal --> EconFinal
    Costs --> EconFinal
    EconFinal --> BudgetFinal["Calculate final budget fit"]
    Funding --> BudgetFinal
    BudgetFinal --> Snapshot["Freeze five final specialist results"]
    Snapshot --> Recommend["Recommendation"]
    Snapshot --> AuditPrep["Code checks and independent Judge lookup"]
    Recommend --> Review["Final Judge review"]
    AuditPrep --> Review
    Review --> Decision{"Correctable issues and rounds left?"}
    Decision -->|"Yes"| Revise["Rerun affected phases and consumers"]
    Revise --> Dispatch["Dispatch only selected phases"]
    Dispatch -.-> Demand
    Dispatch -.-> Geo
    Dispatch -.-> Legal
    Dispatch -.-> Costs
    Dispatch -.-> Funding
    Decision -->|"No"| Report["Report with remaining limitations"]
    Report --> Human["Human decision"]
```

Economics and Budget are each one logical specialist with preparation and finalization phases, not additional agents. Their preparation outputs are provisional. Economics finalization consumes demand, location, legal and cost-preparation outcomes; Budget finalization uses that exact finalized economic ledger plus the prepared funding/timeline facts. Missing evidence yields a typed partial/insufficient-evidence outcome, not indefinite waiting.

Keep the synchronization small: reuse researched costs/funding, calculate financial metrics in Python, and add a short LLM reconciliation only if explanation needs it. Do not rerun full research prompts after the join. Once all five final specialist results are frozen, Recommendation and quality-check preparation can overlap; the final Judge still reads the actual recommendation and current check results.

For the demo, a few asynchronous tasks and typed local state are enough. Do not introduce a distributed scheduler, speculative recommendation or complex event-driven platform.

The original drawing grouped environmental constraints into Geospatial and contained conflicting retry labels. The current plan retains five specialists plus Recommendation and Judge, with **maximum two quality-revision rounds**; transport retries remain separate. Revision arrows indicate possible targets, not a request to rerun every specialist. A revision affecting only final economics/budget can resume there without repeating the first wave.

## Agent roles and dependencies

| Role | Main responsibility | Required context |
|---|---|---|
| Demand | Demand signals, seasonality, target visitors and existing supply | Proposal, relevant local observations/statistics, relevant comparables |
| Geospatial | Access, routes, nearby facilities, infrastructure gaps and spatial context | Proposal geometry, cached GIS/OSM data, relevant local activity observations |
| Environmental/legal | Protected areas, applicable constraints and matters needing verification | Proposal geometry, official layers/documents and cited evidence |
| Economics | Research CAPEX/OPEX in parallel; then finalize benefits and sensitivity | Preparation: proposal/comparables. Finalization: cost preparation plus Demand, Geospatial and Environmental/legal outcomes |
| Budget feasibility | Research funding/timeline in parallel; then calculate final affordability | Preparation: original budget/deadlines/funding. Finalization: prepared funding plus exact finalized economic ledger |
| Recommendation | Reconcile findings and explain a defensible outcome | All five specialist results with their original evidence and blockers |
| Reviewer / Judge | Check evidence, consistency, unsupported claims and specific corrections | Recommendation, all results, code-check findings, pinned comparables and independent retrieval |

There is no extra mandatory manager LLM. Shared proposal context and explicit workflow code coordinate the assessment. All seven planned roles receive common internet search and page-reading tools with evidence capture; web access supplements the local evidence.

Run Demand, Geospatial, Environmental/legal, Economics preparation and Budget preparation concurrently after validation/retrieval. Finalize Economics at the join, then calculate Budget fit from the exact final ledger. Recommendation and Judge preparation overlap on the frozen five-result snapshot; final Judge review waits for Recommendation. Preparation is useful work, not a final verdict.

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
- Every agent result: findings, metrics/calculations, sources, assumptions, uncertainty, missing data, blockers and completion status. Economics/Budget preparation and final outputs have distinct phase/version identifiers; provisional results cannot satisfy a final-result dependency.
- The comparable-project bundle/index version, step input versions, revision counter and history.

Python tools perform numerical and GIS calculations; LLMs explain findings. Keep financial cash flows separate from societal benefits. MVP uncertainty handling is transparent assumptions plus deterministic sensitivity analysis.

The quality gate combines code checks (arithmetic, units, budget, evidence references and constraints) with LLM review (consistency, evidence quality and unsupported claims). Findings identify the responsible module and concrete correction.

Rerun affected phases and downstream consumers only. A changed demand result invalidates final Economics, final Budget, Recommendation and Review/check preparation; independent cost/funding research and unrelated GIS/legal outputs remain reusable if their own inputs are unchanged. A funding-only correction invalidates Budget preparation/finalization and its consumers, not Economics. A materialized snapshot and its checks/review must use matching result versions. Limit quality correction to **two rounds**, independently of network retries. Preserve unresolved findings in the final report. An unavailable tool, insufficient evidence and a rejected investment are distinct states.

## Planned stack and scope

- **Backend:** Python, FastAPI, Pydantic and Microsoft Agent Framework, with explicit workflow orchestration.
- **Frontend:** React and TypeScript; proposal form, analysis progress and evidence-linked report.
- **Spatial tools:** GeoPandas/Shapely and cached OSMnx/NetworkX data.
- **Retrieval:** a small multilingual embedding index plus metadata; local/offline mode is sufficient.
- **Runtime:** one-machine demo with environment-based provider configuration and reproducible fixtures. Redis, Celery, Kubernetes and cloud deployment are not prerequisites.
- **Later:** Monte Carlo (#17, stretch), validated XGBoost/LightGBM demand forecasting (#18) and OR-Tools portfolio optimization (#19). These must not block the P0 demo.

No runnable setup commands or locked library versions exist in this documentation-only baseline. Add verified instructions when implementing #2 rather than inventing commands here.

## Implementation map

All linked implementation issues were open when this context was prepared. Current issue bodies and their latest explicit decisions supply detailed requirements; older sections may predate appended updates.

| Area | Issues |
|---|---|
| Roadmap and priorities | [#1](https://github.com/jeniaxhd/investAdvisor/issues/1) |
| Backend foundation and shared contracts | [#2](https://github.com/jeniaxhd/investAdvisor/issues/2), [#3](https://github.com/jeniaxhd/investAdvisor/issues/3) |
| Regional evidence and internet tools | [#4](https://github.com/jeniaxhd/investAdvisor/issues/4), [#5](https://github.com/jeniaxhd/investAdvisor/issues/5) |
| Demand, geospatial, environmental/legal | [#6](https://github.com/jeniaxhd/investAdvisor/issues/6), [#7](https://github.com/jeniaxhd/investAdvisor/issues/7), [#8](https://github.com/jeniaxhd/investAdvisor/issues/8) |
| Economics and budget | [#9](https://github.com/jeniaxhd/investAdvisor/issues/9), [#10](https://github.com/jeniaxhd/investAdvisor/issues/10) |
| Recommendation and quality review | [#11](https://github.com/jeniaxhd/investAdvisor/issues/11), [#12](https://github.com/jeniaxhd/investAdvisor/issues/12) |
| Workflow, API and frontend | [#13](https://github.com/jeniaxhd/investAdvisor/issues/13), [#14](https://github.com/jeniaxhd/investAdvisor/issues/14), [#15](https://github.com/jeniaxhd/investAdvisor/issues/15) |
| Integrated scenarios and demo | [#16](https://github.com/jeniaxhd/investAdvisor/issues/16) |
| Comparable-project retrieval | [#20](https://github.com/jeniaxhd/investAdvisor/issues/20) |
| Stretch / post-MVP | [#17](https://github.com/jeniaxhd/investAdvisor/issues/17), [#18](https://github.com/jeniaxhd/investAdvisor/issues/18), [#19](https://github.com/jeniaxhd/investAdvisor/issues/19) |

### Parallel development

Agree the minimum JSON/Pydantic examples first (#3); implementation tracks can then start together using typed fixtures:

| Track | Independent work | Integration handoff |
|---|---|---|
| Data and retrieval | #4 corpus, #20 index/search | Canonical source-linked records and comparable bundle |
| Shared tooling and orchestration | #5 tools, #13 phase scheduler | Tool contracts, fake-agent runs and phase events |
| Specialists | #6/#7/#8 plus #9 costs and #10 funding | Preparation and final-result schemas with example outputs |
| Decision and quality | #11 recommendation, #12 checks/Judge | Frozen five-result fixtures and actionable review findings |
| API and interface | #14 API, #15 frontend; prepare #16 scenarios | Shared OpenAPI/event/report examples, fixture adapter |

An issue's completion blocker does not prevent starting against those contracts. Existing accountable developers remain unchanged; agree interfaces and coordinate shared-file edits. Avoid waiting for the entire specialist chain before starting the API, UI or reviewer. Finish #16 by integrating one complete, traceable assessment.

Progress events should distinguish preparation, waiting for required inputs, finalization and completion. Several specialist cards may be active simultaneously; do not show a fabricated percentage or a provisional economic/budget result as final.

Use #16 to verify the positive/modify/reject paths, missing evidence, unavailable external tools and exhausted revision rounds. Keep this context and the diagram references current as implementation decisions change.

## Source notes

This summary is grounded in the repository's issue bodies (#1–#20), the supplied `final_not_really.drawio`, and the project's data-expert brief based on the challenge PDFs. The drawing is a design artifact, not evidence that its modules exist. Dataset descriptions from challenge materials are availability claims to verify against actual files, not a statement that ingestion is complete.
