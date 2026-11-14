# Instructions for contributors and AI agents

Read README.md and your current issue before work. The latest scope is a small hackathon demo.

- Four plain, tool-free analyst LLM calls: Demand, Location, Economics and Budget. One further tool-free call produces the recommendation.
- Never register tools/functions, browsing, retrieval, GIS, calculators or code execution with any model. Ordinary backend JSON loading/validation and the supplied-input budget-gap calculation are allowed.
- Feed prepared local context and manually selected comparables directly into messages. No vector search or ingestion platform.
- Use ordinary async Python/asyncio.gather, FastAPI, one provider wrapper and a simple React/TypeScript page. No agent/workflow framework or background jobs.
- No separate Judge, automatic quality-revision loop, version graph, training or optimization.
- Keep assumptions/synthetic data, unknowns and source IDs clear. Saved reports must be labeled Saved demo.
- Four START tasks: #2 @strongsasha, #3 @bodikqq, #8 @hullss, #20 @jeniaxhd. Follow-ups: #13, #6, #11 and #16 respectively.
- Only the eight implementation issues listed in README are active demo scope. Merged/closed issue bodies and historical diagrams are not requirements.
- Keep README and the current diagram consistent with agreed demo changes. Implement one working example before adding extras.
