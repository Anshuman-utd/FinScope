# Phase 1 verification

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

Session expiration uses fixed-lifetime reauthentication. Email verification/recovery, OAuth, production ingress abuse controls, distributed SEC pacing and deployment infrastructure are outside this phase. The README documents the required deployment settings and operational boundaries. Phase 2 AI features remain unimplemented by design.
