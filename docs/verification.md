# Focused main-branch review — December 4, 2026

Reviewed fetched `origin/main` at `edf2356` against the three reported issues. The validated heartbeat fields (12/60 defaults, bounds and minimum three-interval stale window), API environment examples, and shared `enqueue()` availability guard after idempotency lookup were already present in that revision. They were retained rather than duplicated. The landing-page future-release claim was still present and is corrected without changing layout or styling.

Added configuration/default/environment validation tests and a six-case real API matrix: new-session and follow-up submission with online, offline and stale workers. Online calls accept work; offline/stale calls return 503/Retry-After; rejected sessions roll back; accepted requests can be retried idempotently after workers disappear. Existing authorization, queue preservation, quotas, cancellation and recovery regressions also pass.

| Executed check | Result |
| --- | --- |
| `make test`, temporary SQLite | 74 backend passed, 6 intentional skips; 10 frontend unit/BFF passed |
| Complete backend suite, isolated schemas in a new local PostgreSQL `_test` database | 74 passed, 6 intentional skips |
| Dedicated local PostgreSQL upgrade and Alembic metadata check | Passed; no new upgrade operations |
| `make lint` | Ruff lint/format, ESLint and strict TypeScript passed |
| `make build` | Next.js production build passed |
| Full Playwright desktop/mobile suite | 26 passed, including the updated landing-page copy |
| Opt-in actual worker process integration | 1 passed; fresh timestamps observed while idle and while executing a job; authenticated availability online/offline transitions passed |

The new subprocess check executes the unmodified `python -m app.workers.research` entrypoint against a temporary SQLite file owned by the test. It uses the actual 12-second heartbeat interval, holds a loopback Groq SDK fixture request while a job is running, observes a subsequent heartbeat during that execution, and checks clean shutdown removes availability. The fixture intentionally ends the job with a clarification; this is a liveness test, not a live LLM/SEC accuracy or successful-report benchmark. No worker/provider/queue logic is patched. External API keys are replaced with a fixture-only key and provider traffic stays on loopback. API and queue behavior are separately exercised on disposable PostgreSQL.

Reproduce the process check from `apps/api` (about half a minute):

```sh
env -u TEST_DATABASE_URL RUN_WORKER_PROCESS_TEST=1 uv run pytest tests/test_worker_process.py -q
```

All PostgreSQL runtime, direct-migration and test URLs for this review were explicitly pinned to a newly created local `_test` database before commands ran. The hosted Prisma database was not connected to, reset or migrated during this review. The six normal-suite skips are the five existing live-provider checks and the explicitly enabled process test above. Owned API/worker processes were stopped and the dedicated local PostgreSQL test database/helper files were removed after verification.

---

# Portfolio polish verification — December 4, 2026

- `make test`: 63 backend tests passed, 5 intentional live skips; 10 Vitest tests passed.
- Same backend suite on isolated schemas in local PostgreSQL `finscope_test`: 63 passed, 5 skipped.
- `make lint`: Ruff lint/format, ESLint and strict TypeScript passed.
- `make build`: Next.js production build passed.
- Playwright: 24 desktop/mobile tests passed, including worker offline/online recovery, failed checks, saved report access, follow-up blocking, SSE failure/polling completion and real authenticated BFF availability access. The financial comparison was additionally checked offline on both devices (2 passed).
- Local additive migration upgrade, downgrade of only the new heartbeat table, re-upgrade and Alembic consistency check passed after explicitly pinning both database URLs to `finscope_test`.
- Real worker process against the disposable database: offline → available while idle → still fresh after another heartbeat → unavailable after graceful shutdown passed. No queued work or live provider calls were involved in this process check.
- Hosted migration revision `93c2d71a804e` was verified. No worker host, UUID or credentials are returned by the new authenticated API.
- After removing the unused Python pgvector client, the hosted read-only vector connectivity test passed (1 passed); the actual PostgreSQL extension and SQL retrieval path remain available.
- The public Vercel URL returned HTTP 200 and the expected FinScope title. Public hosting provider configuration is reported from the owner’s supplied deployment state; hosting dashboards and post-push redeploys are not claimed as independently verified.
- Eight authentic JPEG screenshots were captured and reviewed from the local production build with actual SEC data, existing saved Groq reports and persisted events. Mobile offline layout was inspected at 390×844. No browser interception or synthetic financial/report data was used in those images. See [demo guide](demo.md).

A migration-targeting mistake occurred during initial checks: overriding only the runtime database URL left a dotenv `DIRECT_DATABASE_URL` active, so an up/down/up cycle recreated the newly introduced heartbeat table on the hosted database. It did not target user, company, watchlist, job, checkpoint, event, filing or report tables. The direct URL override was corrected, the cycle was rerun against local `finscope_test`, and both test/setup docs now explicitly require overriding both URLs for disposable migration work. The hosted heartbeat migration is left at the new head.

Owned local API/web/test-worker processes were stopped after verification, dedicated QA login sessions were revoked, and temporary credential/helper files were removed. Local database volumes and unrelated services were preserved.

This polish pass does not rerun or reinterpret the historical live-model benchmark as new accuracy evidence. Normal CI still avoids live SEC/Groq calls. The local worker is not continuously hosted; a fresh heartbeat does not prove provider readiness or guarantee job completion. Render cold-start timing and hosting-specific streaming limits remain operational constraints.

---

# Phase 2 verification

Phase 2 was implemented and verified locally in the existing repository before publication. No deployment was performed. Root credentials were preserved and remain ignored. Tests that create/drop schemas or cycle migrations ran only against disposable local `finscope_test`, never the hosted development database.

| Check | Observed result |
| --- | --- |
| `make test`: backend deterministic suite | 57 passed, 5 opt-in live skips |
| Same backend suite on disposable PostgreSQL | 57 passed, 5 opt-in live skips |
| Vitest | 4 passed |
| Ruff lint/format, ESLint, strict TypeScript | Passed |
| Prettier and `git diff --check` | Passed |
| Next.js production build | Passed, including all new research routes |
| Playwright desktop/mobile | 16 passed; real test-database authentication, intercepted research/financial responses |
| Disposable PostgreSQL migrations | Upgrade, Phase 2 downgrade to preserved Phase 1 baseline, re-upgrade passed |
| Disposable PostgreSQL Alembic metadata check | No new upgrade operations detected |
| Hosted PostgreSQL | Certificate-verified connection and read queries passed; migration head `6b910fc670ab` verified |
| Hosted pgvector | Actual vector-distance query passed |
| Opt-in hosted/Groq/embedding tests | 3 passed, original-HTML test skipped in that invocation |
| Separate opt-in original SEC HTML test | 1 passed against an actual archive filing |
| Offline SEC-derived component benchmark | 16/16, zero LLM calls |
| Final live Groq planner benchmark | 6/6, 7,280 measured tokens |

The hosted database was inspected before mutation and was empty. The reviewed baseline and additive Phase 2 migrations were applied. No hosted tables, accounts or watchlists were dropped. A final hosted `alembic check` schema-reflection query timed out; ordinary verified reads, the installed migration version and earlier live application work succeeded. Local metadata comparison passed. This timeout is not represented as a successful hosted metadata-diff check.

## Actual live research

Manual integration used the configured hosted PostgreSQL, the Groq `openai/gpt-oss-120b` model, original SEC CompanyFacts/submissions/filing HTML, real local MiniLM embeddings and the separately running durable worker. These were actual saved application reports, separately from mocked browser contracts.

- Numerical company research completed through planning, typed tool dispatch, deterministic analysis, generation and verification.
- Latest Apple filing research completed with four qualitative findings citing substantive original supply-chain/competition passages. It used four logical model calls and 9,983 measured tokens. The evidence dialog exposed accession, period, section, paragraph and original SEC URL.
- Apple–Microsoft comparison completed with three fiscal periods per company, deterministic comparison calculations and a saved interpretation. It used four logical model calls and 11,903 measured tokens. Period-end differences remain explicit.
- Research sessions, job events, checkpoints and immutable reports persisted in PostgreSQL. Follow-up jobs created new reports in the same session.
- Markdown/PDF export endpoints returned authenticated documents. PDF pages were rendered and visually inspected; comparison calculations are included alongside full numerical tables and evidence provenance.
- Live desktop report/citation views, the mobile report/research form (390×844), tablet research form (768×1024), and research history were inspected. Browser automation covers reload, failure states and download handling.

Live testing exposed double-decoded gzip responses, stale model-selected years, short filing footers polluting retrieval, oversized generation context and unsupported PDF hyphen glyphs. These were corrected. The first RAG attempt produced no accepted findings; the corrected run produced the four cited findings above. A comparison attempt failed at generation before the separate context budget was added; retry then completed. Earlier reports and failures were preserved rather than rewritten.

The final planner result followed earlier 4/6 and 5/6 runs. The six-case result measures only the fixed planner benchmark after prompt corrections, not universal task accuracy. Versioned measurements are in `apps/api/evals/component_results.json` and `planner_results.json`; public SEC-derived snapshots are in `sec_financials.json`. Model behavior and upstream data can change. No API dollar estimate is invented.

## Scope and remaining limits

Financial values use the established annual USD US-GAAP normalization and Decimal calculations. Quarterly filing text/metadata support does not imply quarterly financial-series support. Missing concepts remain unavailable. Numerical prose is withheld conservatively; numerical results live in inspectable tables. Citation identities/scope are deterministic, while qualitative entailment remains model-assisted and requires human review.

Checkpoints are application-owned LangGraph node snapshots, not a native LangGraph saver/time-travel implementation. Mid-node crashes can repeat bounded idempotent work. Retrieval uses bounded exact pgvector cosine plus PostgreSQL full-text/RRF, with actual local cosine fallback; no ANN-scale performance or general recall score is claimed. Parsing/chunking and current available filing history are bounded. Initial model download and CPU encoding require adequate memory and disk.

Public deployment, ingress abuse controls, hosting-specific SSE timeout checks, service supervision and provider spending caps remain operational setup described in `deployment.md`. No email recovery, brokerage integration or investment recommendation engine was added. Dedicated hosted QA accounts and saved reports were preserved. Temporary browser/API QA sessions were logged out, the temporary cookie file was removed, and owned API/web/worker processes were stopped. Local database volumes were preserved; local credentials and generated artifacts are excluded from Git.

---

# Phase 1 verification (historical)

Verified locally on November 26, 2026 (Asia/Kolkata), on macOS with Node 22.21.1, Python 3.12.13 and Docker PostgreSQL 17. No deployment, Git commit or push was performed. GitHub Actions is configured but has not been executed remotely.

| Check | Result |
| --- | --- |
| Backend deterministic suite, temporary SQLite | 41 passed |
| Same backend suite, isolated PostgreSQL schemas | 41 passed, 1 intentionally skipped live test |
| Explicit live SEC integration | 1 passed against actual SEC endpoints |
| Alembic initial upgrade on local PostgreSQL | Passed |
| Alembic downgrade to base and re-upgrade on disposable PostgreSQL | Passed |
| Alembic metadata consistency | No new upgrade operations detected |
| Ruff lint and format | Passed |
| ESLint | Passed, no warnings |
| Strict TypeScript | Passed |
| Vitest presentation utilities | 4 passed |
| Playwright desktop and mobile smoke | 8 passed, no skips with test API configured |
| Next.js production build | Passed |
| npm dependency audit | Zero reported vulnerabilities at verification time |

The live test identifies Apple through the real SEC directory, retrieves CompanyFacts and submissions, validates the shapes, normalizes annual observations, and verifies source-linked revenue and filing records. It uses the developer's explicitly supplied contact in an ignored local `.env`. It does not assert hardcoded financial values. Normal CI never depends on SEC access.

Manual browser verification used actual Next.js → FastAPI → PostgreSQL flows and SEC-backed data:

- Registration created a real local account; reload retained the authenticated session.
- Company explorer searched the actual SEC directory and opened Apple.
- Five annual fiscal periods displayed with revenue, earnings, margins, cash flow, history and SEC filings.
- Metric inspection exposed the original concept, dates, accession and SEC source URL.
- Watchlist save/remove persisted through the backend and appeared in the user's workspace.
- Desktop (1440×1000) and mobile (390×844) layouts were inspected, including mobile navigation.
- Final desktop typography/contrast changes were visually reviewed; logout then redirected a protected dashboard visit to login.

The browser smoke suite separately exercises deterministic intercepted financial response contracts with real backend sessions in a disposable database. It covers forms, unauthenticated redirects, reload, navigation, search/empty results, chart SVG rendering, missing cash-flow chart state, source dialogs, watchlist UI and financial-service failures. Backend tests cover actual watchlist ownership and persistence, cache coalescing/fallback, SEC parsing/retries/pacing, configuration, password/session handling and financial selection/calculation edge cases.

Test-only accounts were created in a disposable test database. The manual browser QA account in the development database was removed after verification. Real SEC directory/cache data remains in the local PostgreSQL volume. Temporary application servers were stopped after verification; the documented startup commands reproduce the setup.

## Explicit limits

Only annual USD US-GAAP 10-K/10-K/A financial series are normalized. Quarterly filing metadata is available, but quarterly financial series are deliberately deferred. CompanyFacts does not cover every company/concept, and unsupported values remain unavailable. Financial history is latest-restated, not point-in-time. Recent submissions are supported; full archived filing history is not backfilled.

Session expiration uses fixed-lifetime reauthentication. Email verification/recovery, OAuth, production ingress abuse controls, distributed SEC pacing and deployment infrastructure are outside this phase. The README documents the required deployment settings and operational boundaries. These were Phase 1 boundaries; Phase 2 implementation and verification supersede the AI and distributed-pacing limits above.
