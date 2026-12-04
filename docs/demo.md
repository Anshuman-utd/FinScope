# Portfolio screenshots and recording guide

Captured on December 4, 2026 from the local Next.js production build, backed by the configured application API/PostgreSQL and actual SEC data. The completed research and event history are existing real Groq/LangGraph runs from November 26; they were not regenerated or fabricated for screenshots. The QA account has no personal email visible in the captured views. No credentials, cookies, private database identifiers or hosting details appear in these images. JPEG screenshots are used to keep repository assets small.

## Screenshot gallery

### Main dashboard

![Dashboard with a saved SEC-covered company](assets/screenshots/dashboard.jpg)

### Company financial dashboard

![Apple annual financial metrics from SEC CompanyFacts](assets/screenshots/company-financials.jpg)

### Research workspace and actual unavailable worker state

![Worker unavailable while company and report links remain usable](assets/screenshots/research-workspace.jpg)

### Completed research report

![Real saved Apple risk disclosure research](assets/screenshots/research-report.jpg)

### Persisted agent progress

![Completed workflow execution record from real persisted events](assets/screenshots/agent-progress.jpg)

This is a completed execution record, not simulated live activity. The full timeline continues below the captured viewport.

### Company comparison

![Actual Apple–Microsoft annual revenue and deterministic comparisons](assets/screenshots/company-comparison.jpg)

### Source evidence viewer

![Original SEC passage, section, accession and reporting period](assets/screenshots/source-evidence.jpg)

### Mobile worker availability

![Mobile workspace while the AI worker is offline](assets/screenshots/research-mobile.jpg)

No requested screenshots remain missing. A demo video still needs to be recorded; no video URL has been invented.

## Suggested recording

1. Open the verified public application, sign in with a dedicated showcase account and open Apple financials.
2. Inspect a financial source or calculation, including its SEC filing link.
3. Compare Apple and Microsoft and explain issuer-defined fiscal periods and unavailable data.
4. Show the real offline worker state: new AI work is disabled while history/reports remain accessible.
5. Start the current local worker against the same database. Use **Check again** or wait for polling, then submit a research question.
6. Show real persisted execution stages, allow the actual job to complete, and inspect a cited passage in the resulting report. Do not substitute edited progress or synthetic output.
7. Download the report and revisit it from saved history.

Record only when SEC/Groq and the local worker are available. Hide email addresses, browser password prompts, environment files, logs, cookies and provider dashboards. Recheck the whole recording before adding a real video link to the README.

## Suggested GitHub About settings

Description: **Agentic financial research with LangGraph, Groq, SEC filing RAG, source-backed reports, and durable PostgreSQL jobs.**

Website: put `https://fin-scope-coral.vercel.app` in the repository’s About website field (already listed and HTTP-verified during this work).

Topics: `agentic-ai`, `langgraph`, `groq`, `rag`, `pgvector`, `financial-analysis`, `sec-edgar`, `fastapi`, `nextjs`, `postgresql`, `generative-ai`, `portfolio-project`.

These are suggestions; repository metadata was not changed automatically.
