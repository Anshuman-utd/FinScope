# Pages, API and configuration

Public: `/`, `/login`, `/signup`. Protected: `/dashboard`, `/companies`, `/companies/[ticker]`, `/watchlist`, `/settings`, `/research`, `/research/[id]`, `/research/history`, `/compare`, `/reports`, `/reports/[id]`.

All backend business endpoints use `/api/v1`:

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/health` | Checks database connectivity |
| POST | `/auth/register`, `/auth/login` | Creates an opaque cookie session |
| GET | `/auth/me` | Returns the authenticated profile |
| POST | `/auth/logout` | Revokes the current session |
| GET | `/companies/search?q=&offset=0&limit=20` | Locally cached ticker/name search |
| GET | `/companies/{ticker}` | Company directory metadata |
| GET | `/companies/{ticker}/financials` | Five annual periods, reported and derived metrics, provenance, freshness |
| GET | `/companies/{ticker}/filings?offset=0&limit=20` | Cached recent 10-K/10-Q metadata and original links |
| GET | `/watchlist` | Current user's companies |
| PUT / DELETE | `/watchlist/{company_id}` | Idempotent save/remove scoped to the session user |

Research endpoints are also authenticated:

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/research/availability` | Fresh worker status, authenticated; no worker identifiers |
| POST / GET | `/research/sessions` | Create/enqueue research or list/search history |
| GET / DELETE | `/research/sessions/{id}` | Owned session, questions, jobs and reports; safe terminal-session deletion |
| POST | `/research/sessions/{id}/jobs` | Idempotent contextual follow-up |
| GET | `/research/jobs/{id}` | Persisted status and safe errors |
| POST | `/research/jobs/{id}/cancel` | Cancel and fence active work |
| GET | `/research/jobs/{id}/events` | Authenticated SSE, cursor replay and keepalives |
| POST | `/research/compare` | Deterministic comparison of two or three companies |
| GET | `/research/reports` or `/research/reports/{id}` | Owned saved reports and immutable evidence |
| GET | `/research/reports/{id}/export?format=markdown` | Markdown download; `format=pdf` also supported |

Filing ingestion runs inside durable research jobs. There is no arbitrary-URL ingestion endpoint or unrestricted agent execution.

Company and watchlist endpoints require authentication. Write requests require exact `Origin: <WEB_ORIGIN>` and `X-FinScope-Request: 1`. The frontend supplies these through a restricted same-origin proxy. Financial values are decimal strings, not binary floating-point API amounts. Missing metrics are absent from a period's `values`; the UI shows a dash.

## Configuration

| Variable | Where | Purpose / default |
| --- | --- | --- |
| `POSTGRES_PASSWORD` | Root | Required by local Docker Compose |
| `DATABASE_URL` | API | Required `postgresql+asyncpg://` connection URL |
| `WEB_ORIGIN` | API and web | Exact public origin; development default `http://localhost:3000` |
| `API_INTERNAL_URL` | Web server | Backend origin; default `http://127.0.0.1:8000` |
| `SEC_USER_AGENT` | API | Project identity and real developer contact; required for live ingestion |
| `ENVIRONMENT` | API | `development`, `test`, or `production` |
| `SECURE_COOKIES` | API | `false` locally; mandatory `true` in production |
| `SESSION_HOURS` | API | Fixed session lifetime; 168 hours, range 1–720 |
| `SEC_TIMEOUT` | API | HTTPX request timeout, 30 seconds |
| `SEC_REQUESTS_PER_SECOND` | API | Database-coordinated pacing, default 3, max 5 |
| `DIRECTORY_TTL_HOURS` | API | 168 hours |
| `FACTS_TTL_HOURS` | API | 24 hours |
| `FILINGS_TTL_HOURS` | API | 6 hours |

Phase 2 also supports optional `DIRECT_DATABASE_URL` for migrations; `GROQ_API_KEY` / `GROQ_MODEL`; `EMBEDDING_MODEL` / `EMBEDDING_DIMENSIONS`; `VECTOR_ENABLED`; and research duration, document, chunk, token, call, concurrency and lease limits. Defaults and complete names are in `apps/api/.env.example`. A missing Groq key does not break Phase 1, but research fails with an actionable configuration error.

Opaque session tokens are generated with cryptographic randomness; no JWT signing secret is needed. Only SHA-256 token digests are persisted. Configuration and database credentials stay server-side. Local `.env` files and caches are ignored.


New research and follow-up creation return HTTP 503 with `Retry-After: 15` when no heartbeat is fresh. Existing idempotent retries return the original job even offline. Database/check failures return a safe 503 rather than an invented online status. Read, cancellation and deterministic comparison endpoints do not require a worker.

Worker liveness defaults: `WORKER_HEARTBEAT_SECONDS=12`, `WORKER_STALE_SECONDS=60`. API/worker use the same thresholds; model validation requires at least three heartbeat intervals per stale window. See [worker operations](research-jobs.md).
