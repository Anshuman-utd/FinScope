# Architecture

FinScope is a modular FastAPI monolith and a separate Next.js App Router frontend. PostgreSQL is the system of record. Phase 2 adds a PostgreSQL-backed research queue, a Groq provider adapter, LangGraph execution and local embeddings with hybrid retrieval. No Redis or paid embedding API is required.

```mermaid
flowchart LR
  Browser -->|same-origin cookie requests| Next[Next.js pages + restricted BFF]
  Next -->|server-side cookie forwarding| API[FastAPI /api/v1]
  API --> Auth[Session + ownership services]
  API --> Companies[Company service + persistent cache]
  Companies --> SEC[Allowlisted HTTPX SEC client]
  Companies --> Normalizer[Pure annual normalization + calculations]
  Auth --> PG[(PostgreSQL)]
  Companies --> PG
```

## Boundaries

`api/v1` owns HTTP semantics, input validation, response contracts and authentication dependencies. `services/auth.py` owns Argon2 and session lifecycle. `services/companies.py` owns cache freshness, synchronization, search and database persistence. `services/sec/client.py` owns HTTP transport, pacing and retries. `services/financials/normalize.py` owns deterministic period selection and calculations; it performs no network/database I/O.

The lifespan context owns pooled HTTPX and SQLAlchemy resources and disposes them on shutdown. Database dependencies commit before the response is sent (`scope="function"`) and roll back on failure. Upstream and database failures have actionable status codes. Logs are structured and omit bodies, passwords, cookies and query strings. Use `--no-access-log` in production so Uvicorn does not emit request URLs independently.

## Authentication

Registration and login set a 384-bit random opaque token in a host-only HttpOnly, SameSite=Lax cookie. Secure is mandatory in production. PostgreSQL holds only the digest, user ID and fixed expiration. Passwords use Argon2id, hashed and verified in the thread pool. Unknown accounts perform the same password-verification work; login errors are generic. Case-normalized email has a uniqueness constraint, including race handling.

Sessions persist through reload, expire after 168 hours by default, and are revoked on logout or replaced on another login in the same browser. Expired session rows are purged during new session issuance. Expiration requires reauthentication; there is deliberately no half-implemented refresh-token system. There is no localStorage authentication.

The BFF forwards cookies only to a configured backend, permits only known API roots and safe path segments, disables caching and redirects, forwards Set-Cookie individually, and rejects mutations without the exact configured public Origin and a custom request header. FastAPI applies the same checks independently; CORS permits one configured origin. A hostile website cannot set the custom header without a successful CORS preflight. GET endpoints have no user-specific mutations (cache population is internal provider synchronization).

Server layouts verify the session against FastAPI, rather than merely checking cookie presence. API endpoints remain the authoritative authorization layer on every operation. Watchlist queries always use the authenticated user ID; clients cannot supply an owner.

Database-backed throttle buckets cap auth attempts by hashed email (10/minute) and direct peer IP (30/minute). Advisory locks serialize bucket updates on PostgreSQL. Failed attempts are committed separately. Behind the BFF, peer IP is a shared server address; deployment ingress must provide additional per-client limits. Arbitrary forwarded-IP headers are intentionally ignored. This is a conservative portfolio foundation, not a replacement for ingress abuse protection and account recovery.

## UI and state

Server components handle page composition and protected profile/session access. Interactive company data uses TanStack Query, centralized typed contracts and mutation invalidation. A Radix Slot/shadcn-style Button primitive provides accessible reusable base controls; native dialogs handle focus and keyboard dismissal for provenance inspection. Recharts receives numeric projections for drawing only; API monetary values remain decimal strings. Tables provide the same values for accessible inspection.

The visual system uses a fixed desktop research sidebar, mobile navigation drawer, restrained green accents, source-oriented cards, honest empty states and responsive charts/tables. No synthetic company data is shipped into live UI. The research workspace exposes persisted jobs, model interpretations and inspectable SEC evidence.

## Deployment constraints

Run the API and research worker as separate processes. PostgreSQL advisory locks coordinate SEC pacing and cache fills across both processes and replicas. Cold company requests remain synchronous with bounded timeouts/retries; document ingestion and research run in the worker. Production ingress must enforce per-client abuse controls, and worker resources must accommodate the local embedding model.

## Phase 2 extension

See [agent architecture](agent-architecture.md), [RAG pipeline](rag-pipeline.md) and [research jobs](research-jobs.md) for the implemented boundaries. API and worker share verified-TLS SQLAlchemy configuration and database-coordinated SEC pacing. The original cookie/session/BFF architecture remains authoritative. Streaming/export forwarding extends only the research allowlist and preserves Origin/CSRF checks.

Research work executes in a separate leased worker with resumable node snapshots. Reports preserve the exact normalized financial snapshots and quoted evidence rather than depending on mutable current company tables. Frontend research routes reuse the app shell, typed API helpers, financial charts, dialogs and source inspection patterns.

## Worker liveness and public operation

The public frontend/API use Vercel/Render and Prisma Postgres. The current worker is locally operated, with no continuous uptime claim. Independent database-clock heartbeats advertise idle/busy process liveness; authenticated availability gates new jobs after idempotency lookup. Jobs, leases and reports remain durable when presence expires. The UI polls availability and retains saved content during outages. See [worker operations](research-jobs.md) for configuration and failure behavior.
