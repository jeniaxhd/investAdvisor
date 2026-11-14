# Instructions for contributors and AI agents

Read README.md and your current issue before work. The latest scope is a small hackathon demo.

- Four plain, tool-free analyst LLM calls: Demand, Location, Economics and Budget. One tool-free Judge call reviews the four results, then one tool-free call produces the recommendation: six model requests per normal run.
- Never register tools/functions, browsing, retrieval, GIS, calculators or code execution with any model. Ordinary backend JSON loading/validation and the supplied-input budget-gap calculation are allowed.
- Feed prepared local context and manually selected comparables directly into messages. No vector search or ingestion platform.
- Use ordinary async Python/asyncio.gather, FastAPI, one provider wrapper and a simple React/TypeScript page. No agent/workflow framework or background jobs.
- Judge checks quality and separately returns project_outcome. MODIFY or REJECT reruns all four analysts with Judge feedback, then Judge, at most twice (three rounds). Preserve original inputs and allow negative results to remain negative. SUPPORT/INSUFFICIENT_EVIDENCE or unavailable Judge stops the loop. Retry only a technically failed analyst once before marking unavailable. #13 implements this in ordinary async Python; no version graph, training or optimization.
- Keep assumptions/synthetic data, unknowns and source IDs clear. Saved reports must be labeled Saved demo. An unavailable Judge is explicitly labeled and yields INSUFFICIENT_EVIDENCE.
- Four START tasks: #2 @strongsasha, #3 @bodikqq, #8 @hullss, #20 @jeniaxhd. Follow-ups: #13, #6, #11 (Judge + recommendation) and #16 respectively. #12 remains merged into #11.
- Only the eight implementation issues listed in README are active demo scope. Merged/closed issue bodies and historical diagrams are not requirements.
- Keep README and the current diagram consistent with agreed demo changes. Implement one working example before adding extras.

- Shared contracts and four prompts live in shared/; read docs/contracts.md and examples/ before implementing follow-ups. User-facing text is Slovak. Fixtures are synthetic Saved demo reports, not real observations or live model runs.

- Frontend presentation uses semantic CSS tokens, a shared Button, and local bitmap topic assets; preserve the existing wire contract and report validation when restyling.

- Live assessment estimates cost once before the analyst rounds; preserve original budget/parameters, validate line totals and range, and keep legacy snapshots read-only.
- Return additive numeric score fields with evidence-based reasons; missing ratings remain null and the frontend must not map verdict labels to constants.

- Budget comparisons use deterministic arithmetic on validated cost estimates; improvement costs are independent alternatives tied to a cost line, never cumulative savings or assumed funding.
