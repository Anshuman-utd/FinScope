# Durable research execution

Start the API and worker independently:

```sh
make api
make worker
make web
```

HTTP requests create sessions and enqueue jobs in PostgreSQL; they do not run expensive filing ingestion or model inference in FastAPI background tasks. Each worker process executes one job at a time. The public demonstration currently operates this worker locally; availability is intermittent. A continuously hosted worker is a future operational upgrade.

Claims use `SELECT ... FOR UPDATE SKIP LOCKED` and commit an owner token, attempt count and lease expiry atomically. A heartbeat renews the lease using separate sessions. Checkpoint/event publication and final report commits re-lock and validate the current lease token. A stale worker cannot publish after another worker recovers the job. Failed heartbeats cancel local execution. Database outages are retried without logging connection strings.

A process interruption leaves a recoverable lease. After expiry, another worker claims the job and resumes the last completed graph stage, respecting original start time and bounded attempts. After the attempt limit, the job becomes failed. Provider retries are bounded inside the provider adapter. An ordinary terminal failure is retried by submitting a follow-up/new job, not by an infinite automatic requeue loop.

Per-user row locks serialize active-job quota checks and idempotent creation. A session has at most one active job; a user has two by default. Idempotency keys survive browser retries. Cancellation changes the persisted job to cancelled and emits a terminal event; heartbeats and publication checks fence further work. A request already in flight may consume provider resources until cancellation is observed, but cannot publish a cancelled report.

Progress is persisted in `research_events`, ordered by monotonic IDs. The authenticated SSE endpoint accepts `after` and `Last-Event-ID`. It replays missed events, sends keepalives, caps each connection lifetime and stops on terminal state. The restricted BFF forwards the response stream without buffering, preserves content type and event cursor, and propagates disconnect cancellation. The client deduplicates IDs and uses status polling as a fallback. No token or credential is embedded in an event URL.

API and worker SEC clients additionally use a PostgreSQL transaction advisory lock to coordinate request spacing across processes sharing this database. Keep all services sharing the egress IP on the same coordination database/rate budget. An unrelated deployment using a different database would not share the limiter.

Research snapshots include financial facts, calculations, source passages and normalization/embedding versions. Completed reports are immutable per job. Session follow-ups create distinct jobs and reports; report views and downloads enforce ownership. There is no automatic destructive cleanup of hosted records.

## Independent worker availability

`worker_heartbeats` holds one random UUID per worker process and a database-clock UTC `last_seen`. A separate asyncio task publishes every 12 seconds while idle and busy; it does not replace job lease renewal. Updates use an upsert, so different workers cannot overwrite each other. A worker is fresh for 60 seconds by default. Database-clock writes and comparisons avoid clock skew between API and worker hosts.

`GET /api/v1/research/availability` requires the existing cookie session and returns only `status` (`available` or `unavailable`) and `retry_after_seconds` (`15`), with no-store caching. Query/database errors produce a safe HTTP 503, not an online status. Backend creation checks freshness after idempotency lookup and before inserting a new job. Existing idempotent retries return the original job even offline; a new creation/follow-up returns HTTP 503 with a recovery message and `Retry-After: 15`. Rejected session creation rolls back without leaving an orphan session.

No queue rows are failed or deleted because worker presence becomes stale. Read endpoints, exports, cancellation and deterministic comparison do not require a worker. Graceful worker shutdown deletes only its own heartbeat; crashes naturally expire. Future heartbeats clean heartbeat rows older than one day, without touching jobs or research data.

The web client checks every 15 seconds, checks again on focus, and disables new work if the result is offline, failed or stale. An unavailable worker does not hide saved report content. SSE interruptions retain periodic persisted job-status polling; terminal jobs stop reconnecting failed streams. Loss of a heartbeat cannot prove that a provider call will succeed or guarantee completion of work already queued.
