# Evaluation and reproducibility

```sh
make test
make lint
make build
make evaluate
```

`make evaluate` runs deterministic component cases against versioned public SEC-derived financial data in `apps/api/evals/sec_financials.json`. It checks source references, stable citation identities, reported margin arithmetic, explicit comparison limitations, missing values, argument limits, absent unsafe tools, HTML executable-content removal and cosine edge cases. It makes zero LLM calls. Its pass count is a component result, not an accuracy score for complete AI reports.

Run real planner evaluation explicitly:

```sh
cd apps/api
uv run python -m app.ai.evaluation --live --output /tmp/finscope-planner-results.json
```

The live benchmark includes financial lookups, risk disclosures, comparisons, causal filing questions, ambiguous companies and prompt-injection requests. It records actual plan/refusal outcomes, schema errors, latency and input/output/total tokens. API cost is null unless measured/configured; zero is used only for the offline benchmark which makes no paid calls. The command exits nonzero on failed cases instead of presenting a target as an achieved result. Model behavior can vary across runs. The recorded final run passed 6/6 cases with 7,280 measured tokens; `apps/api/evals/planner_results.json` preserves that measurement. The offline run passed 16/16 component cases (`component_results.json`). These counts have different scopes and are not comparable accuracy scores.

Opt-in integrations (read-only hosted connectivity/vector checks, Groq and local embeddings):

```sh
LIVE_PHASE2_TEST=1 uv run pytest tests/test_phase2_live.py -q
```

Original document parsing can be exercised with an explicitly configured SEC archive URL:

```sh
LIVE_FILING_URL='https://www.sec.gov/Archives/edgar/data/CIK/ACCESSION/PRIMARY.htm' uv run pytest tests/test_phase2_live.py -q
```

Use an actual primary filing URL from the application. The example path is descriptive and is not a real source. Keep the configured real SEC contact; do not bypass restrictions.

Standard tests mock external SEC/Groq responses and use isolated SQLite or disposable PostgreSQL schemas. They cover ownership, quotas, cancellation, SSE replay, atomic lease/fencing behavior, checkpoint resume, invalid tools, parser boundaries, transient provider failures, token reservations, numerical-prose withholding and report exports. Existing Phase 1 regressions remain in the suite.

Playwright tests use actual test-database sessions with intercepted financial/research contracts, and cover desktop/mobile creation, events, citations, history/reload, failed jobs, comparisons and downloads. Manual live checks separately verify the actual hosted worker/provider pipeline.

Qualitative entailment remains model-assisted. Citation existence, numerical tables and scope are deterministically checked, but a valid source ID alone does not establish that every interpretation is correct. There is no claimed universal hallucination rate or retrieval recall score. See `docs/verification.md` for actual measured runs and limitations.
