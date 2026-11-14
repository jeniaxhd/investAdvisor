# Instructions for contributors and AI agents

Read [README.md](README.md) before planning or implementing work. It contains the agreed demo workflow, data limits, issue map and accountable owners.

- Build one small, runnable hackathon example first.
- Read the assigned issue and latest updates. #4–#15/#20 can start immediately alongside #2/#3; do not wait for #3 to close. Use minimal local fixtures/stub adapters, agree field shapes in parallel and adopt #3's final shared models during #16 integration. Only #16 requires the full real-component integration.
- Run four branches concurrently after validation/retrieval: Demand, Geospatial, Economics and Budget.
- Environmental/legal screening (#8) is a module inside Geospatial (#7), not a fifth top-level agent.
- Recommendation (#11) reconciles assumptions, calls the economic calculator (#9), then calculates budget fit (#10) from that exact ledger. Branch estimates are not final reconciled numbers.
- Preserve shared proposal constraints, evidence IDs, assumptions, result versions and at most two quality-revision rounds.
- Rerun affected modules and actual consumers; always regenerate affected reconciliation and review.
- Distinguish observed, calculated, assumed, synthetic and unknown values.
- Keep README and docs/diagrams/parallel-workflow.drawio consistent with agreed changes.
