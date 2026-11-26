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

The visual system uses a fixed desktop research sidebar, mobile navigation drawer, restrained green accents, source-oriented cards, honest empty states and responsive charts/tables. No synthetic company data is shipped into live UI. AI capabilities are described as future work only.

## Deployment constraints

Single API process/worker is the default. Pacing is shared within that process, and cache fills use PostgreSQL advisory transaction locks across processes. Multiple replicas require aggregate SEC request coordination or appropriately divided rate budgets. Cold external requests remain synchronous in Phase 1 and use bounded timeouts/retries; background refresh can be introduced behind the company service later.

## Phase 2 extension

See [agent architecture](agent-architecture.md), [RAG pipeline](rag-pipeline.md) and [research jobs](research-jobs.md) for the implemented boundaries. API and worker share verified-TLS SQLAlchemy configuration and database-coordinated SEC pacing. The original cookie/session/BFF architecture remains authoritative. Streaming/export forwarding extends only the research allowlist and preserves Origin/CSRF checks.

Research work executes in a separate leased worker with resumable node snapshots. Reports preserve the exact normalized financial snapshots and quoted evidence rather than depending on mutable current company tables. Frontend research routes reuse the app shell, typed API helpers, financial charts, dialogs and source inspection patterns.

## Phase 2 additive revisions

`1fc0215b3454` adds research and filing-document tables. `6b910fc670ab` enables available pgvector support and creates the full-text index. The configured hosted database was inspected as empty, the Phase 1 schema was applied, then these additive revisions were applied. No hosted downgrade/reset was run.

| Table | Ownership and behavior |
| --- | --- |
| `research_sessions` | User-owned question, selected companies, title and timestamps |
| `research_jobs` | User/session ownership, unique session/idempotency key, queue status, attempt count, fenced lease, safe error and timestamps |
| `research_events` | Ordered, persistent per-job progress/tool/document/terminal events; no secret-bearing prompts |
| `research_checkpoints` | Per-job JSON graph state and next node; separate from canonical financial facts |
| `research_reports` | One immutable report per job, user/session foreign keys, exact financial/evidence snapshots and usage |
| `filing_documents` | Public filing identity, checksum, parser/model/dimension identity, status/error, ingestion timestamp; unique filing/parser/model |
| `filing_chunks` | Stable hash identity, document/ordinal uniqueness, section/paragraph, text and JSON vector |

Foreign keys are indexed and cascade with the owning record. The FTS expression index is managed explicitly by its migration and excluded from autogenerate comparison because backend reflection does not round-trip it reliably. Vector similarity uses pgvector casts over stored JSON vectors, with a genuine bounded cosine fallback. An ANN index is not claimed.

Normalization version `annual-v2` adds operating cash-flow growth through the same deterministic calculation service and changes cache marker identity; earlier report snapshots retain their original version and values. Later updates do not mutate saved research reports.

## Phase 2 document and calculation additions

The original SEC transport now supports bounded streamed HTML downloads through the same host allowlist and retry policy. API and separate worker requests share PostgreSQL advisory-lock pacing. See [RAG pipeline](rag-pipeline.md) for parsing, section-aware chunking, model identity and source metadata.

Operating cash-flow growth follows the existing revenue-growth rule: consecutive compatible annual ends, positive prior operating cash flow, matching monetary units, then `(current / prior - 1) * 100` using Decimal. Missing or nonpositive prior values remain unavailable. The cache/report normalization identity is `annual-v2`.

Research planning never silently substitutes model-inferred historical years for "latest". Explicit question years are filters; otherwise source services choose actual available periods. Reports still show issuer fiscal ends and comparison limitations.

## Implemented Phase 2 boundaries

The financial tool layer, Groq adapter, typed LangGraph workflow, local filing embeddings, hybrid retrieval, immutable report snapshots, leased research worker, progress SSE, comparisons, history/follow-ups and report exports now exist. Read [agent architecture](agent-architecture.md) for the actual implementation; the earlier suggestions above remain historical context rather than an unimplemented checklist.

Next improvements should be driven by measured failures: larger retrieval/entailment benchmarks; efficient typed-vector/ANN indexes beyond bounded exact scans; document archive backfills and better inline-XBRL/table parsing; native LangGraph saver/time-travel integration if needed beyond node-boundary resume; operational worker health/metrics; account recovery/verification and production ingress controls; validated IFRS/quarterly normalization; and independently reproducible immutable raw-fact snapshots. Do not claim universal financial reasoning correctness from a small successful benchmark.
