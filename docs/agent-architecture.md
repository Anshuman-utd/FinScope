# Agentic research architecture

Phase 2 extends the existing financial monolith. It does not replace session authentication, SEC normalization, or the company/watchlist APIs.

```mermaid
flowchart TD
  UI[Authenticated Next.js research workspace] --> BFF[Restricted BFF: cookies, origin checks, streaming]
  BFF --> API[FastAPI research API]
  API --> Queue[(PostgreSQL sessions, jobs, events)]
  Queue --> Worker[Separate leased worker process]
  Worker --> Plan[Groq: validated research plan]
  Plan --> Tools[Groq selects allowlisted typed tools]
  Tools --> Financial[Existing SEC financial services]
  Tools --> Decision{Filing evidence needed?}
  Decision -->|yes| RAG[Download, parse, embed, hybrid retrieval]
  Decision -->|no| Math[Deterministic annual calculations]
  RAG --> Math
  Math --> Draft[Groq: evidence-linked interpretation]
  Draft --> Verify[Groq support review + deterministic citation/prose guards]
  Verify --> Report[(Immutable report snapshots)]
  Report --> UI
  Worker --> Checkpoints[(Node boundary checkpoints)]
  Queue --> SSE[Persisted event sequence SSE]
  SSE --> BFF
```

## Actual LangGraph execution

`agents/workflow.py` builds a typed `StateGraph`: plan → gather → conditional documents → analyze → generate → verify. Planning, tool selection, drafting and support review use Groq. SEC retrieval, tool validation, calculations, comparisons, source construction and final structural checks use ordinary Python. Tool selection returns real function calls; the worker executes only registered functions after Pydantic validation. Required financial coverage is gathered deterministically even if the model omits a necessary financial lookup.

The six tools are `get_company_profile`, `get_financial_statements`, `calculate_financial_ratios`, `list_company_filings`, `search_filing_documents` and `compare_company_metrics`. They preserve SEC provenance and enforce company scope and time limits. There is no shell, generated Python, arbitrary SQL or arbitrary-URL tool. Statements are validated with existing Pydantic contracts. Ratios reuse the Phase 1 calculator; operating cash-flow growth is an additive deterministic metric. Snapshot normalization version is now `annual-v2`.

An application-owned checkpoint records JSON state and the next LangGraph node after each completed stage, separately from canonical financial tables. Reserved model-call budgets are checkpointed before dispatch. The graph's START router resumes at the saved next node after an abandoned lease is recovered. These are node-boundary resumable LangGraph snapshots, not LangGraph's native saver/time-travel API. A mid-node crash can repeat bounded idempotent work; reports publish only under the current lease token.

## Evidence and generation

Reported and calculated amounts are immutable financial snapshots in the saved report. Financial citation IDs derive from stable hashes of ticker/value/provenance. Document IDs resolve to original filing chunks, with accession, period, section, paragraph and checksum. The model can reference only backend-provided IDs. Generation evidence is capped at 12,000 serialized characters by default, prioritizing filing passages and balancing financial evidence across companies; complete snapshots remain in the report.

Qualitative generation is deliberately separate from authoritative numerical presentation. The prompt prohibits numerical prose; deterministic verification withholds numerical or spelled-out quantified claims, unknown citations, disclosure claims without document citations, and cross-filing-change claims without both documents. An LLM support-review pass checks qualitative entailment. This reduces hallucinations but does not prove truth; reports explicitly state that entailment checking is model-assisted. Financial tables provide exact reported and calculated values, with inspectable sources.

Missing documents produce limitations and partial financial results. A report can contain no qualitative findings if verification cannot support them. No source is invented to fill a gap. Explicit user years constrain coverage; "latest" uses actual available SEC periods rather than the model's training-date assumptions.

Follow-up jobs inherit session companies and a bounded summary of the previous report. They use the same graph and tools and produce a new immutable report; they do not silently rewrite earlier evidence.

## Provider and execution limits

`ai/groq.py` centralizes SDK usage, timeouts, transient retries, Retry-After handling, JSON-object generation, Pydantic validation and one schema-correction attempt. GPT-OSS models use low reasoning effort. JSON-object mode plus application validation is intentional; it does not assume every configurable model supports strict schema constraints together with tool calling.

Defaults: three companies, three documents, ten retrieved passages, eighteen tool calls, six logical LLM calls, 24,000 token budget, ten-minute research deadline, two concurrent jobs per user and two worker lease attempts. Transient provider requests have at most three attempts. Conservative budget reservations survive crashes; successful responses record measured input/output/total tokens. These are bounded application controls, not a replacement for account-level Groq spending limits. No API cost estimate is invented when provider pricing is unconfigured.
