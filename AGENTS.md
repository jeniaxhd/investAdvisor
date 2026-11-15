# Instructions for contributors and AI agents

Read README.md and your current issue before work. The latest scope is a small hackathon demo.

- User inputs are place, goals/problem and available budget, never a facility choice. Backend prepares the fixed parking/cottage/toilets demo candidates. Four plain, tool-free analyst calls each assess all three candidates. One tool-free Judge scores all candidates, then one tool-free call explains the comparison: six model requests per normal run.
- Never register tools/functions, browsing, retrieval, GIS, calculators or code execution with any model. Ordinary backend JSON loading/validation and the supplied-input budget-gap and fixed-score arithmetic are allowed.
- Feed prepared local context and manually selected comparables directly into messages. No vector search or ingestion platform.
- Use ordinary async Python/asyncio.gather, FastAPI, one provider wrapper and a simple React/TypeScript page. No agent/workflow framework or background jobs.
- Judge checks quality and assigns all 20 fixed criteria (four per analyst plus four Judge criteria), integer scores 1–10 with reasons and sources. Backend computes the equally weighted average; >=7/10 supports further preparation only without critical blockers, known funding gap, unavailable analysis or material evidence gaps. Below threshold ends as not recommended. No score-driven full repeats; retry only a technically failed analyst once. See docs/scoring.md.
- Keep assumptions/synthetic data, unknowns and source IDs clear. Saved reports must be labeled Saved demo. An unavailable Judge is explicitly labeled and yields INSUFFICIENT_EVIDENCE.
- Four START tasks: #2 @strongsasha, #3 @bodikqq, #8 @hullss, #20 @jeniaxhd. Follow-ups: #13, #6, #11 (Judge + recommendation) and #16 respectively. #12 remains merged into #11.
- Only the eight implementation issues listed in README are active demo scope. Merged/closed issue bodies and historical diagrams are not requirements.
- Keep README and the current diagram consistent with agreed demo changes. Implement one working example before adding extras.

- Shared contracts and four prompts live in shared/; read docs/contracts.md and examples/ before implementing follow-ups. User-facing text is Slovak. Fixtures are synthetic Saved demo reports, not real observations or live model runs.

- The UI uses POST /recommend and OpportunityReport. POST /assess remains a legacy single-project integration endpoint. Never offer parking/cottage/toilets as user inputs; show them as assessed output options with reasons. Candidate costs are explicitly synthetic demo estimates.

- Frontend presentation uses semantic CSS tokens, a shared Button, and local bitmap topic assets; preserve the existing wire contract and report validation when restyling.

- Legacy POST /assess estimates cost once before its single scored round; preserve original budget/parameters, validate line totals and range, and keep legacy snapshots read-only.
- Return additive numeric score fields with evidence-based reasons; missing ratings remain null and the frontend must not map verdict labels to constants.

- Budget comparisons use deterministic arithmetic on validated cost estimates; improvement costs are independent alternatives tied to a cost line, never cumulative savings or assumed funding.

- PDF export: each candidate has its own downloadable dossier. Saved scenarios use prebuilt offline PDFs; live or changed snapshots POST to /reports/{candidate_id}.pdf. Keep static /reports/<scenario>/ assets out of the API proxy. Only the exact canonical cottage presentation snapshot may receive its hypothetical financial appendices. Rebuild scripts/build_pdf_reports.py after changing report content or fixtures. See docs/pdf-reports.md.
