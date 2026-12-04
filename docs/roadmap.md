# Delivery status and focused roadmap

## Implemented foundation

Next.js/FastAPI with database-backed opaque sessions, ownership/CSRF protection, SEC company search, annual USD US-GAAP normalization, Decimal calculations, provenance inspection, watchlists and isolated regression tests.

## Implemented agentic research

Typed financial tools, a configurable Groq adapter, explicit LangGraph nodes and conditional retrieval, SEC filing ingestion, local MiniLM embeddings, bounded pgvector/full-text hybrid retrieval, source-linked interpretations and deterministic report tables. PostgreSQL persists jobs, fenced leases, node-boundary checkpoints, progress events, history/follow-ups and immutable reports. The frontend provides research, company comparisons, citation dialogs and Markdown/PDF exports. See [agent architecture](agent-architecture.md) and [RAG pipeline](rag-pipeline.md).

## Portfolio polish

Independent database-clock worker heartbeats, authenticated availability, backend offline submission enforcement after idempotency lookup, automatic UI checks and unavailable states, SSE polling recovery, safe hosting-error messages, actual screenshots, updated deployment/setup documentation and focused regression coverage.

The frontend/API are deployed on Vercel/Render with Prisma Postgres. The research worker is locally operated and intermittently available. New work requires a fresh heartbeat; offline status does not fail or erase queued jobs. See [worker operations](research-jobs.md) and [verification](verification.md).

## Next improvements

1. Operate a continuously hosted worker with supervision, operational metrics and alerting; validate hosting-specific SSE timeouts and ingress abuse controls.
2. Expand retrieval relevance and qualitative entailment benchmarks using measured failures. Small fixed benchmark pass counts are not universal accuracy scores.
3. Improve SEC inline-XBRL/table parsing, archived submissions coverage and ingestion throughput. Move to typed vector/ANN indexes only when bounded exact scans are insufficient.
4. Add validated quarterly/IFRS normalization and security identities scoped by provider/exchange before expanding markets. Preserve actual fiscal dates, currency, unavailable values and concept limitations in comparisons.
5. Add account recovery/verification and deliberate session-lifecycle improvements. Keep credentials and personal data out of prompts and logs.
6. Consider a native LangGraph saver/time-travel implementation if node-boundary recovery no longer meets requirements; retain immutable report inputs and execution budgets.

Changes should reuse the existing services and tested contracts. Models select trusted tools and interpret evidence; authoritative financial calculations stay deterministic. No trade execution or investment-attractiveness ranking is planned as part of this portfolio scope.
