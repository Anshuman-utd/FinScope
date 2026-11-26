# Phase 2 deployment preparation

No deployment is performed by this work. The intended services are Next.js on Vercel, a FastAPI web service, a separate always-running Python research worker on Render or an equivalent host, and managed PostgreSQL. An API-only deployment will leave jobs queued.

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
