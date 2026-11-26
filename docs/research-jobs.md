# Durable research execution

Start the API and worker independently:

```sh
make api
make worker
make web
```

HTTP requests create sessions and enqueue jobs in PostgreSQL; they do not run expensive filing ingestion or model inference in FastAPI background tasks. Each worker process executes one job at a time. Run one worker initially on a non-sleeping service.

Claims use `SELECT ... FOR UPDATE SKIP LOCKED` and commit an owner token, attempt count and lease expiry atomically. A heartbeat renews the lease using separate sessions. Checkpoint/event publication and final report commits re-lock and validate the current lease token. A stale worker cannot publish after another worker recovers the job. Failed heartbeats cancel local execution. Database outages are retried without logging connection strings.

A process interruption leaves a recoverable lease. After expiry, another worker claims the job and resumes the last completed graph stage, respecting original start time and bounded attempts. After the attempt limit, the job becomes failed. Provider retries are bounded inside the provider adapter. An ordinary terminal failure is retried by submitting a follow-up/new job, not by an infinite automatic requeue loop.

Per-user row locks serialize active-job quota checks and idempotent creation. A session has at most one active job; a user has two by default. Idempotency keys survive browser retries. Cancellation changes the persisted job to cancelled and emits a terminal event; heartbeats and publication checks fence further work. A request already in flight may consume provider resources until cancellation is observed, but cannot publish a cancelled report.

Progress is persisted in `research_events`, ordered by monotonic IDs. The authenticated SSE endpoint accepts `after` and `Last-Event-ID`. It replays missed events, sends keepalives, caps each connection lifetime and stops on terminal state. The restricted BFF forwards the response stream without buffering, preserves content type and event cursor, and propagates disconnect cancellation. The client deduplicates IDs and uses status polling as a fallback. No token or credential is embedded in an event URL.

API and worker SEC clients additionally use a PostgreSQL transaction advisory lock to coordinate request spacing across processes sharing this database. Keep all services sharing the egress IP on the same coordination database/rate budget. An unrelated deployment using a different database would not share the limiter.

Research snapshots include financial facts, calculations, source passages and normalization/embedding versions. Completed reports are immutable per job. Session follow-ups create distinct jobs and reports; report views and downloads enforce ownership. There is no automatic destructive cleanup of hosted records.
