# Phase 2 integration handoff

Phase 1 provides authenticated ownership, company identity, annual statements, deterministic calculations, normalized persistence, source provenance, and a research-oriented frontend. No speculative AI infrastructure is installed.

## Reuse before adding infrastructure

- Wrap `CompanyService.get`, `financials` and `filings` as typed financial tools. Pass a request/job-owned AsyncSession; do not create a hidden database session inside each agent tool.
- Reuse `normalize` and `calculate` for financial math. Models may select tools or explain results; they should not replace deterministic computation.
- Return existing Pydantic schemas and full provenance from tool adapters. Use original filing accessions/periods as citation identities rather than generated URLs or model-provided citations.
- Apply the current authenticated user dependency and ownership patterns to every research session/report/job endpoint. Never accept user IDs as proof of ownership.

## Suggested additions

1. Add `research_sessions`, `research_jobs`, `tool_runs`, and `reports` with user foreign keys, explicit states, idempotency keys and timestamps. Add migrations, authorization tests and cancellation semantics before background execution.
2. Add a provider adapter boundary around SEC retrieval when introducing a second real provider. Migrate company/security identity to include provider, market/exchange and provider-specific identifiers before supporting Indian/international tickers.
3. Add filing documents/chunks referencing existing `filings` IDs, accession and document URL. Retrieve original documents through allowlisted backend connectors, record checksums/version/parse status, and preserve page/section spans.
4. Introduce a worker system only for actual long-running ingestion/research work. Keep API requests short; model job state in PostgreSQL and make retries safe. Add bounded SSE/WebSocket progress endpoints with per-user authorization and reconnection cursors.
5. Add LangGraph and an LLM-provider interface within a research service. Persist graph checkpoints separately from canonical financial facts. Keep prompts, retrieved text, executable tools and model outputs distinct; treat filing text as untrusted input.
6. Add pgvector migrations when document retrieval exists. Scope retrieval by company, form, fiscal period and permitted user workspace. Evaluate retrieval and citation correctness before allowing generated conclusions.
7. Introduce evaluation cases covering numerical correctness, unsupported claims, source entailment, restatement policy and tool failure recovery. Add tracing with credential/PII redaction and per-job cost/time budgets.

## Address current limits explicitly

Current normalized data is a latest-restated snapshot, not an immutable point-in-time research source. Add versioned observation/snapshot IDs so saved reports can reproduce exact inputs after refresh. Include normalization version in snapshot keys when methodology evolves.

Quarterly series require separate tested standalone-quarter normalization, YTD subtraction rules and compatible source contexts. Foreign issuers require IFRS/20-F and currency coverage. Current search is a small local directory scan suitable for roughly ten thousand securities; trigram/full-text indexing can follow measured needs.

SEC pacing is process-local. Distributed workers/replicas must share an aggregate limiter or receive a coordinated rate allocation. Raw facts and normalized snapshots share PostgreSQL; large document bodies should use object storage with checksums, not unbounded embedding in tool traces.

Before a public multi-user deployment, add ingress abuse limits, email verification/recovery, account management and appropriate monitoring. The present seven-day fixed session with secure reauthentication is coherent; retain it or replace it deliberately, rather than layering unrelated token refresh schemes onto it.

Comparisons should align actual fiscal periods, units, revenue/equity concepts and accounting coverage. Similar metric names are insufficient evidence that issuers are directly comparable. Agent tools must surface unavailable data instead of interpolating silently.
