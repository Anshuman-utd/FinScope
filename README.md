# FinScope

**Agentic financial research grounded in SEC disclosures.**

[Open the live application](https://fin-scope-coral.vercel.app) · [Architecture](docs/agent-architecture.md) · [Local setup](docs/local-development.md) · [Verification](docs/verification.md)

FinScope turns company filings and annual financial statements into inspectable research. Explore financial history, compare businesses, ask a research question, follow the agent’s execution, and open the original evidence behind a saved report.

**Deployment:** Next.js runs on Vercel, FastAPI on Render, and PostgreSQL on Prisma Postgres. The research worker currently runs locally and is **not continuously available**. The workspace checks actual worker heartbeats and disables new AI research while offline. Company exploration, deterministic comparisons, research history and saved reports remain accessible when the API is available. Render cold starts can delay initial requests.

## What it does

- **Agentic research:** LangGraph plans the question, Groq selects validated financial tools, and explicit workflow stages gather, analyze, draft and verify evidence.
- **Financial intelligence:** source-linked annual SEC values, Decimal-based growth/margins/cash-flow calculations, and comparisons with fiscal-period alignment notes.
- **Filing RAG:** SEC HTML/Inline XBRL parsing, local Sentence Transformer embeddings, pgvector cosine and PostgreSQL full-text retrieval fused with reciprocal rank fusion.
- **Inspectable reports:** qualitative findings with original filing passages, deterministic numerical tables, citation dialogs, and Markdown/PDF exports.
- **Durable execution:** PostgreSQL jobs, fenced leases, resumable node checkpoints, cancellation, persistent progress events, SSE with status-polling fallback, and contextual follow-ups.
- **Private workspace:** opaque cookie sessions, ownership checks, saved research history and personal watchlists.

## Product tour and demo

![Completed SEC filing research with inspectable evidence](docs/assets/screenshots/research-report.jpg)

| Financial dashboard | Company comparison |
| --- | --- |
| ![Apple annual SEC financials](docs/assets/screenshots/company-financials.jpg) | ![Real Apple and Microsoft comparison](docs/assets/screenshots/company-comparison.jpg) |

These screenshots show the local production build using actual SEC data and previously completed Groq research stored in the application database. They are snapshots, not a guarantee of current worker availability. [Full screenshot gallery and demo guide](docs/demo.md).

**Demo video:** recording pending. The suggested walkthrough covers company financials, citations, research progress, a completed report, comparisons, and the worker’s offline-to-online transition.

## Architecture

```mermaid
flowchart TD
  Browser[Browser] --> Web[Next.js on Vercel]
  Web --> BFF[Restricted same-origin BFF]
  BFF --> API[FastAPI on Render]
  API --> PG[(Prisma Postgres)]
  API --> Financial[SEC financial services + Decimal calculations]
  Financial --> SEC[SEC EDGAR]
  Worker[Locally operated Python worker] -->|idle + busy heartbeat / leased jobs| PG
  Worker --> Graph[LangGraph research workflow]
  Graph --> Groq[Groq: planning, tool selection, interpretation, support review]
  Graph --> Financial
  Graph --> RAG[SEC document parsing + local MiniLM embeddings]
  RAG --> SEC
  RAG -->|pgvector + full-text / RRF| PG
  Graph -->|checkpoints, events, immutable reports| PG
  PG --> API
  API -->|SSE progress, saved reports, exports| BFF
```

The typed graph follows **plan → gather → conditional filing retrieval → analyze → generate → verify**. Model-selected tools are predefined Python functions; financial calculations are deterministic. The model receives bounded evidence and can cite only backend-provided IDs. Citation scope and numerical-prose checks are deterministic; qualitative support review is model-assisted and requires human judgment.

The worker publishes an independent database heartbeat while idle and busy. The authenticated API checks freshness before accepting new jobs; losing availability preserves queued work and existing reports. Job leases and worker liveness are separate concerns. [Worker operations and recovery](docs/research-jobs.md) explain the exact behavior.

## Stack

| Layer | Technologies |
| --- | --- |
| Web | Next.js App Router, React, TypeScript, Tailwind CSS, TanStack Query, Recharts |
| API | Python, FastAPI, Pydantic, SQLAlchemy async, Alembic |
| AI | LangGraph, Groq (`openai/gpt-oss-120b`), typed local tool calling |
| Retrieval | Beautiful Soup, Sentence Transformers MiniLM (384 dimensions), PostgreSQL full-text, pgvector |
| Persistence | PostgreSQL research queue, opaque sessions, checkpoints, events, immutable report snapshots |
| Verification | Pytest, Ruff, Vitest, Playwright, ESLint, TypeScript, offline/live evaluation commands |

## Run locally

Requires Node.js 22.12+, Python 3.12, [uv](https://docs.astral.sh/uv/), and Docker for local PostgreSQL. Preserve existing environment files; the commands below copy examples only when missing.

```sh
cp -n .env.example .env
cp -n apps/api/.env.example apps/api/.env
cp -n apps/web/.env.example apps/web/.env.local
make install
```

Set your own local database password/URL, real SEC contact, and Groq key before continuing. Root `.env` overrides API-local dotenv settings; actual process environment overrides both. Hosted PostgreSQL can be used instead of Docker; keep its TLS verification enabled.

```sh
make db          # local PostgreSQL only
make migrate
make directory  # optional: cache SEC company directory
```

In three separate terminals:

```sh
make api
make worker
make web
```

Open [localhost:3000](http://localhost:3000), create an account, and explore a company. First document ingestion downloads the local embedding model. The API and worker must use the same database. See [complete setup, test-database safety and troubleshooting](docs/local-development.md).

| Setting | Example / purpose |
| --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://USER:PASSWORD@localhost:5432/finscope` |
| `DIRECT_DATABASE_URL` | Optional direct migration URL when using a transaction pooler |
| `SEC_USER_AGENT` | `FinScope Research YOUR_REAL_CONTACT_EMAIL` |
| `GROQ_API_KEY` / `GROQ_MODEL` | Server-only key / `openai/gpt-oss-120b` |
| `WEB_ORIGIN` | `http://localhost:3000`; public HTTPS origin in production |
| `API_INTERNAL_URL` | Server-only backend origin, locally `http://127.0.0.1:8000` |
| `WORKER_HEARTBEAT_SECONDS` / `WORKER_STALE_SECONDS` | Defaults: `12` / `60`; same settings on API and worker |

Complete settings and bounded execution defaults: [API environment example](apps/api/.env.example). Credentials, model caches and local artifacts are ignored by Git.

## Tests and AI evaluation

```sh
make test
make lint
make build
make evaluate
```

The recorded Phase 2 baseline passed 57 backend tests, 4 frontend unit tests and 16 desktop/mobile browser tests. The offline component benchmark passed 16/16 cases with no LLM calls; a six-case live planner run passed 6/6 using 7,280 measured tokens. These are scoped historical measurements, **not a general financial accuracy or hallucination score**. [Verification](docs/verification.md) records the latest polish checks separately; [evaluation](docs/evaluation.md) documents reproduction and opt-in live tests.

Normal tests isolate their database and mock external providers. Destructive schema/migration tests belong only in a disposable database ending in `_test`, never hosted development/production PostgreSQL.

## Deployment and limits

The public frontend/API are deployed; the local worker must be running for new AI research. Apply reviewed migrations before rolling out API/worker changes. Production requires consistent origins, secure cookies, verified database TLS, ingress abuse controls and provider spending limits. An always-running hosted worker is a future operational upgrade, not a current capability. [Deployment and release checklist](docs/deployment.md).

- Structured metrics cover annual USD US-GAAP financials; quarterly filing text does not imply quarterly financial-series support.
- SEC coverage, provider rate limits and account-level model quotas can produce partial results or actionable failures.
- Parsing and exact vector search are bounded; no ANN-scale performance or general retrieval-recall claim is made.
- Checkpoints resume at application-owned LangGraph node boundaries; interrupted nodes can repeat bounded idempotent work.
- A fresh heartbeat indicates worker liveness, not guaranteed SEC/Groq availability or successful completion.
- Interpretations require source review. FinScope provides research and education, not personalized investment advice or trade execution.

Next improvements: continuous worker hosting, broader retrieval evaluation, parser/period coverage, and operational monitoring. [API reference](docs/api.md) · [RAG pipeline](docs/rag-pipeline.md) · [Data model](docs/data-model.md).
