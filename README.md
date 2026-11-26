# FinScope

A financial research workspace built on public SEC EDGAR disclosures. Search US companies, explore source-linked annual financials, inspect calculations and filings, and maintain a private watchlist.

Phase 2 adds LangGraph research workflows, Groq tool calling, SEC filing RAG, durable worker jobs, streaming progress, company comparisons and saved reports. Stock prices, trade execution and personalized investment recommendations remain outside the product.

## Run locally

Requires Node.js 22.12+, npm, Python 3.12+, [uv](https://docs.astral.sh/uv/), and Docker with Compose. The lockfiles pin the tested dependencies. Python 3.12 is the verified backend runtime.

From the repository root:

```sh
cp .env.example .env
cp apps/api/.env.example apps/api/.env
cp apps/web/.env.example apps/web/.env.local
```

Set `POSTGRES_PASSWORD` in root `.env` and the matching password in API `DATABASE_URL`. Set `SEC_USER_AGENT` to `FinScope Research ` followed by your real contact email. Example-domain contact addresses are rejected before any SEC request. The web/API origins must match exactly; use `http://localhost:3000` in the browser, rather than `127.0.0.1:3000`.

```sh
npm ci
cd apps/api
uv sync --locked --python 3.12
cd ../..
docker compose up -d db
make migrate
make directory
```

For hosted Prisma Postgres, preserve your existing root `.env`; do not copy over configured credentials. Root `.env` takes precedence over `apps/api/.env`, and process environment takes precedence over both. Standard PostgreSQL URL schemes are normalized automatically with verified TLS. Configure `GROQ_API_KEY` and `GROQ_MODEL` (the verified model is `openai/gpt-oss-120b`).

Start these in separate terminals from the root:

```sh
make api
```

```sh
make web
```

For AI research, start a third process:

```sh
make worker
```

The first filing job downloads and initializes the local embedding model. No worker means research remains queued; the API does not execute expensive ingestion inline.

Open [FinScope](http://localhost:3000), create your own account, search `AAPL`, and open its dashboard. No demo account or financial seed data is installed. The directory also loads on the first search if you omit `make directory`. First-time financial requests can take a few seconds. SEC availability and coverage vary.

API documentation: [Swagger UI](http://127.0.0.1:8000/docs). Readiness: [health](http://127.0.0.1:8000/api/v1/health). `docker compose stop` preserves local PostgreSQL data.

## Repository

```text
apps/api/
  app/api/v1/         HTTP endpoints and explicit response contracts
  app/core/           Typed environment configuration
  app/db/, models/    Async SQLAlchemy sessions and persistent entities
  app/schemas/        Pydantic request and response schemas
  app/services/       Authentication, company synchronization and caching
    sec/              Allowlisted, paced HTTPX client
    financials/       Annual observation selection and Decimal calculations
  alembic/            Versioned schema migration
  tests/              Deterministic isolated API, SEC and financial tests
apps/web/
  src/app/            Next.js App Router pages, server auth guard and BFF routes
  src/components/     Workspace, authentication, company views, charts and UI
  src/lib/            Typed API client, formatting, server session verification
  tests/              Playwright desktop/mobile smoke tests
  AGENTS.md           Next.js-generated local framework guidance
.github/workflows/    Essential CI checks
docs/                Architecture, methodology, verification and Phase 2 handoff
```

## Pages and API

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

## Checks

```sh
make test
make lint
make build
npm run format:check -w apps/web
```

Fast unit/API tests use a new temporary SQLite database per test, never the configured development database. To run the same suite on PostgreSQL:

```sh
docker compose exec db createdb -U finscope finscope_test
cd apps/api
TEST_DATABASE_URL='postgresql+asyncpg://finscope:YOUR_PASSWORD@localhost:5432/finscope_test' uv run pytest
```

**The PostgreSQL test adapter creates and drops a unique isolated schema per test. Use a dedicated disposable database ending in `_test`.** Browser tests create accounts in its default schema.

Browser form and unauthenticated smoke tests:

```sh
cd apps/web
npx playwright install chromium
npm run test:e2e
```

The authenticated browser smoke test requires an API on a disposable database. Stop any web server on port 3000 first. Migrate `finscope_test`, run its API on 8001, and point the Playwright-started web server at it:

```sh
# Terminal 1, apps/api (substitute your password)
DATABASE_URL='postgresql+asyncpg://finscope:YOUR_PASSWORD@localhost:5432/finscope_test' uv run alembic upgrade head
DATABASE_URL='postgresql+asyncpg://finscope:YOUR_PASSWORD@localhost:5432/finscope_test' uv run uvicorn app.main:app --host 127.0.0.1 --port 8001
# Terminal 2, root
API_INTERNAL_URL=http://127.0.0.1:8001 E2E_API_URL=http://127.0.0.1:8001 npm run test:e2e -w apps/web
```

Browser tests use actual backend sessions and deterministic browser-intercepted financial contracts. They create disposable test accounts; they do not contact SEC. Live SEC verification is separately recorded in [verification](docs/verification.md). To repeat the opt-in live check from `apps/api` with a real SEC contact configured:

```sh
LIVE_SEC_TEST=1 uv run pytest tests/test_live_sec.py -q
```

## Research evaluation

```sh
make evaluate
cd apps/api
# Explicitly opt in to live Groq planner measurements:
uv run python -m app.ai.evaluation --live --output /tmp/finscope-evaluation.json
# Read-only hosted connectivity/vector, Groq and real local embeddings:
LIVE_PHASE2_TEST=1 uv run pytest tests/test_phase2_live.py -q
```

See [agent architecture](docs/agent-architecture.md), [RAG pipeline](docs/rag-pipeline.md), [durable jobs](docs/research-jobs.md), [evaluation](docs/evaluation.md) and [deployment](docs/deployment.md). Benchmark counts are actual measurements with explicit scope; they are not general claims of financial or AI accuracy.

## Deployment preparation

Nothing is deployed. Build Next.js with `npm ci && npm run build` and host `apps/web` on Vercel. Configure server-only `API_INTERNAL_URL` to your backend's HTTPS URL and set `WEB_ORIGIN` consistently in both applications.

For the API, from `apps/api`:

```sh
uv sync --locked --no-dev
uv run --no-dev alembic upgrade head
uv run --no-dev uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-access-log
```

Set `ENVIRONMENT=production`, `SECURE_COOKIES=true`, HTTPS `WEB_ORIGIN`, real SEC contact and managed PostgreSQL URL. Run migrations once as a release step. Use your database provider's certificate-verified SSL connection settings (asyncpg supports `?ssl=require`; use an SSLContext with provider CA/hostname verification where required). Never disable TLS certificate verification to fix a connection error.

Use one API worker and one separate research worker initially. PostgreSQL advisory locks now coordinate SEC request spacing across API and research workers sharing the same database. Every deployment sharing an egress IP must still share the aggregate budget. Keep the API behind ingress request limits; peer-IP throttling sees the Next.js server when proxied. Add trusted ingress limits before public launch. Cross-domain frontend/backend hosting works through the BFF; browser cookies remain host-only on the frontend, and browsers never contact the backend or SEC directly. Do not switch to cross-origin browser authentication without redesigning cookie and CSRF handling.

## Troubleshooting and boundaries

- Database unavailable: start Docker, check `docker compose ps`, password and URL, then run migrations. Health returns 503 when the database cannot be reached.
- SEC 403/429: verify your real User-Agent and lower aggregate request rate. Do not bypass restrictions. Cached data is returned with a stale warning when possible.
- Origin verification failure: use the same host/port in the browser and both `WEB_ORIGIN` settings; restart Next.js after environment changes.
- Reauthentication: sessions expire after seven days by default. Sign in again; there is no sliding refresh endpoint, email reset, OAuth, or email verification in this release.
- Structured financial coverage: annual USD US-GAAP 10-K/10-K/A only. IFRS, foreign annual forms, company extensions, debt ratios, quarterly financial series and historical submissions archive backfills are deferred. Recent filing metadata includes 10-Q; this does not imply quarterly metric support.
- Directory searches are limited/paginated; removed SEC listings are retained locally to preserve saved-company references. This is a research directory, not a guarantee of current listing status.

See [architecture](docs/architecture.md), [data model](docs/data-model.md), [SEC methodology](docs/sec-integration.md), and [Phase 2 roadmap](docs/roadmap.md).
