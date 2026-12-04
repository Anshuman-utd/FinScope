# Deployment and worker operations

The public application is deployed at https://fin-scope-coral.vercel.app: Next.js on Vercel, FastAPI on Render, and PostgreSQL on Prisma Postgres. The research worker is currently operated locally because the API uses Render’s free tier. It is not hosted continuously. Render cold starts and temporary API outages remain possible. New research is accepted only while a worker heartbeat is fresh; existing queued jobs are preserved offline. This repository update does not provision an always-running worker.

Use the same protected environment for API and worker: `DATABASE_URL`, optional `DIRECT_DATABASE_URL`, SEC identity/rate settings, `GROQ_API_KEY`, `GROQ_MODEL`, embedding identity/dimensions and research budgets. Keep the Groq key server-side. Root `.env` overrides the API-local dotenv file; process environment overrides both. Neither file belongs in Git.

Standard `postgres://` and `postgresql://` URLs normalize to SQLAlchemy asyncpg. Hosted connections use a default certificate/hostname-verifying SSL context even with `sslmode=require`; remote TLS disabling is rejected. The configured database uses a working direct PostgreSQL connection. If using a transaction-pooler URL later, set `DIRECT_DATABASE_URL` for migrations when your provider requires it. No direct credentials are invented.

The SQLAlchemy adapter disables prepared-statement caches, generates unique statement names, and uses NullPool to avoid conflicting session state under transaction pooling. Prisma's pooler can own pooling when used. On a direct URL this opens short-lived connections and is appropriate for the initial low-concurrency deployment; monitor connection latency/limits before increasing replicas. Initial hosted schema was empty; reviewed additive migrations were applied without dropping existing tables or user data.

From `apps/api`, install and release:

```sh
uv sync --locked --no-dev
uv run --no-dev alembic upgrade head
```

API service:

```sh
uv run --no-dev uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-access-log
```

Separate worker service:

```sh
uv run --no-dev python -m app.workers.research
```

Set `ENVIRONMENT=production`, `SECURE_COOKIES=true` and the same HTTPS `WEB_ORIGIN` in both backend and frontend. Next.js uses server-only `API_INTERNAL_URL`. The browser stays same-origin through the restricted BFF; no cross-origin token storage is introduced.

Provision disk/cache and CPU/RAM for the local embedding model. Cold model download/initialization and document encoding can take time. The model runs on CPU; GPU hardware is not required. Pin identity/dimensions consistently. PostgreSQL needs pgvector extension permission for the preferred vector path; bounded Python cosine fallback is available when it is absent. Current exact vector queries are not an ANN-scale search service.

Configure ingress abuse limits and Groq account spending caps in addition to application job/token limits. Preserve streaming through your hosting proxy and use polling fallback where a platform truncates SSE. Keep shared SEC pacing coordinated across every service using the egress IP. Supervise worker restarts; leases recover interrupted work after expiration. Database health remains `/api/v1/health`.

## Heartbeat release and verification

Apply the additive `93c2d71a804e` migration before releasing the new API and worker. It creates only `worker_heartbeats` and its timestamp index. API and worker must share `WORKER_HEARTBEAT_SECONDS=12` and `WORKER_STALE_SECONDS=60`; defaults work without additional settings. The stale threshold must cover at least three heartbeat intervals. Restart the local worker after updating its code. Old worker versions do not publish presence and therefore cannot enable new submissions.

The heartbeat is liveness, not a provider-readiness guarantee. Stop the worker cleanly to remove its row immediately. A crash, sleep or lost database connection ages out within the stale window. The UI polls every 15 seconds and fails closed when checks fail. Stale rows are excluded from availability immediately and records older than one day are cleaned on future heartbeats. Multiple worker UUIDs coexist; no IDs, hosts or heartbeat timestamps are exposed through the endpoint.

Authenticate in the workspace, stop the worker, and open `/research`: submission must be disabled while history/reports remain usable. Start `make worker` against the same database and use **Check again** (or wait for polling); submission becomes enabled. Stop it and check again after the stale window if the process was killed forcibly. Existing queued jobs must remain queued and resume under the existing lease/recovery rules.

For disposable migration checks, explicitly set **both** `DATABASE_URL` and `DIRECT_DATABASE_URL` to the same local `_test` database. Setting only `DATABASE_URL` can still send Alembic to an independently configured hosted direct URL. Never run a downgrade/reset test with a hosted migration target.
