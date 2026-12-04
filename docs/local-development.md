# Local development and verification

Requires Node.js 22.12+, npm, Python 3.12+, [uv](https://docs.astral.sh/uv/), and Docker with Compose. The lockfiles pin the tested dependencies. Python 3.12 is the verified backend runtime.

From the repository root:

```sh
cp -n .env.example .env
cp -n apps/api/.env.example apps/api/.env
cp -n apps/web/.env.example apps/web/.env.local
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

The first filing job downloads and initializes the local embedding model. A fresh worker heartbeat is required for new research. Existing queued jobs remain queued while the worker is offline. The API never executes expensive ingestion inline.

Open [FinScope](http://localhost:3000), create your own account, search `AAPL`, and open its dashboard. No demo account or financial seed data is installed. The directory also loads on the first search if you omit `make directory`. First-time financial requests can take a few seconds. SEC availability and coverage vary.

API documentation: [Swagger UI](http://127.0.0.1:8000/docs). Readiness: [health](http://127.0.0.1:8000/api/v1/health). `docker compose stop` preserves local PostgreSQL data.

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
DATABASE_URL='postgresql+asyncpg://finscope:YOUR_PASSWORD@localhost:5432/finscope_test' DIRECT_DATABASE_URL='postgresql+asyncpg://finscope:YOUR_PASSWORD@localhost:5432/finscope_test' uv run alembic upgrade head
DATABASE_URL='postgresql+asyncpg://finscope:YOUR_PASSWORD@localhost:5432/finscope_test' uv run uvicorn app.main:app --host 127.0.0.1 --port 8001
# Terminal 2, root
API_INTERNAL_URL=http://127.0.0.1:8001 E2E_API_URL=http://127.0.0.1:8001 npm run test:e2e -w apps/web
```

Browser tests use actual backend sessions and deterministic browser-intercepted financial contracts. They create disposable test accounts; they do not contact SEC. Live SEC verification is separately recorded in [verification](verification.md). To repeat the opt-in live check from `apps/api` with a real SEC contact configured:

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

See [agent architecture](agent-architecture.md), [RAG pipeline](rag-pipeline.md), [durable jobs](research-jobs.md), [evaluation](evaluation.md) and [deployment](deployment.md). Benchmark counts are actual measurements with explicit scope; they are not general claims of financial or AI accuracy.

## Troubleshooting and boundaries

- Database unavailable: start Docker, check `docker compose ps`, password and URL, then run migrations. Health returns 503 when the database cannot be reached.
- SEC 403/429: verify your real User-Agent and lower aggregate request rate. Do not bypass restrictions. Cached data is returned with a stale warning when possible.
- Origin verification failure: use the same host/port in the browser and both `WEB_ORIGIN` settings; restart Next.js after environment changes.
- Reauthentication: sessions expire after seven days by default. Sign in again; there is no sliding refresh endpoint, email reset, OAuth, or email verification in this release.
- Structured financial coverage: annual USD US-GAAP 10-K/10-K/A only. IFRS, foreign annual forms, company extensions, debt ratios, quarterly financial series and historical submissions archive backfills are deferred. Recent filing metadata includes 10-Q; this does not imply quarterly metric support.
- Directory searches are limited/paginated; removed SEC listings are retained locally to preserve saved-company references. This is a research directory, not a guarantee of current listing status.

See [architecture](architecture.md), [data model](data-model.md), [SEC methodology](sec-integration.md), and [Phase 2 roadmap](roadmap.md).

When exercising migration downgrades, verify both runtime and direct migration URLs resolve to the disposable local database. Root dotenv direct URLs remain active unless explicitly overridden.

If port 8000 is already in use, run `cd apps/api && uv run uvicorn app.main:app --host 127.0.0.1 --port 8002` and start the web app from root with `API_INTERNAL_URL=http://127.0.0.1:8002 make web`. Keep the public local origin at `http://localhost:3000`.
