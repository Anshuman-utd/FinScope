import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError

from app.models.research import ResearchJob, ResearchSession, WorkerHeartbeat
from app.services.research import availability
from app.services.research.jobs import claim
from tests.conftest import register
from tests.test_research import body


async def clear_workers(sessions):
    async with sessions() as db:
        await db.execute(delete(WorkerHeartbeat))
        await db.commit()


async def test_authenticated_online_offline_stale_and_multiple_workers(stack):
    client, sessions, app = stack
    assert (await client.get("/api/v1/research/availability")).status_code == 401
    await register(client)
    online = await client.get("/api/v1/research/availability")
    assert online.json() == {"status": "available", "retry_after_seconds": 15}
    assert "test-worker" not in online.text and "last_seen" not in online.text
    async with sessions() as db:
        worker = await db.get(WorkerHeartbeat, "test-worker")
        worker.last_seen = await availability.database_time(db) - timedelta(
            seconds=app.state.settings.worker_stale_seconds + 1
        )
        await db.commit()
    assert (await client.get("/api/v1/research/availability")).json()["status"] == "unavailable"
    await availability.touch(sessions, "second-worker")
    assert (await client.get("/api/v1/research/availability")).json()["status"] == "available"
    await availability.forget(sessions, "test-worker")
    assert (await client.get("/api/v1/research/availability")).json()["status"] == "available"
    await availability.forget(sessions, "second-worker")
    assert (await client.get("/api/v1/research/availability")).json()["status"] == "unavailable"


async def test_offline_submission_rolls_back_but_preserves_queue_and_idempotency(stack):
    client, sessions, app = stack
    await register(client)
    created = (await client.post("/api/v1/research/sessions", json=body())).json()
    sid, jid = created["session"]["id"], created["job"]["id"]
    await clear_workers(sessions)
    retry = await client.post("/api/v1/research/sessions", json=body())
    assert retry.status_code == 201 and retry.json()["job"]["id"] == jid
    followup_retry = await client.post(f"/api/v1/research/sessions/{sid}/jobs", json=body())
    assert followup_retry.status_code == 202 and followup_retry.json()["id"] == jid
    for path in ["/sessions", f"/sessions/{sid}/jobs"]:
        response = await client.post("/api/v1/research" + path, json=body("new-request-1234"))
        assert response.status_code == 503 and response.headers["retry-after"] == "15"
        assert "temporarily unavailable" in response.json()["detail"]
    assert (await client.get(f"/api/v1/research/sessions/{sid}")).status_code == 200
    assert (await client.get("/api/v1/research/reports")).status_code == 200
    async with sessions() as db:
        assert await db.scalar(select(func.count()).select_from(ResearchSession)) == 1
        job = await db.get(ResearchJob, jid)
        assert job.status == "queued" and job.attempts == 0
    await availability.touch(sessions, "recovered-worker")
    recovered = await claim(sessions, app.state.settings)
    assert recovered["id"] == jid
    assert (await client.post(f"/api/v1/research/jobs/{jid}/cancel")).json()[
        "status"
    ] == "cancelled"


@pytest.mark.parametrize("error", [SQLAlchemyError("private DB details"), TimeoutError()])
async def test_database_failure_returns_safe_503_never_online(stack, monkeypatch, error):
    client, sessions, _ = stack
    await register(client)
    monkeypatch.setattr(availability, "database_time", AsyncMock(side_effect=error))
    for method, path in [(client.get, "/availability"), (client.post, "/sessions")]:
        response = await method(
            "/api/v1/research" + path, **({"json": body()} if path == "/sessions" else {})
        )
        assert response.status_code == 503
        assert "private DB details" not in response.text
        assert "Database unavailable" in response.json()["detail"]
    async with sessions() as db:
        assert await db.scalar(select(func.count()).select_from(ResearchSession)) == 0


async def test_idle_presence_recovers_after_outage_and_cleans_only_expired_records(
    stack, monkeypatch
):
    _, sessions, app = stack
    async with sessions() as db:
        now = await availability.database_time(db)
        db.add(WorkerHeartbeat(worker_id="expired", last_seen=now - timedelta(days=2)))
        await db.commit()
    await availability.touch(sessions, "live-peer")
    async with sessions() as db:
        assert await db.get(WorkerHeartbeat, "expired") is None
        assert await db.get(WorkerHeartbeat, "live-peer") is not None
    original = availability.touch
    recovered, calls = asyncio.Event(), 0

    async def transient(sessions, worker_id):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise SQLAlchemyError("simulated outage")
        await original(sessions, worker_id)
        if calls >= 3:
            recovered.set()

    monkeypatch.setattr(availability, "touch", transient)
    settings = app.state.settings.model_copy(update={"worker_heartbeat_seconds": 0.2})
    pulse = asyncio.create_task(availability.presence(sessions, settings, "idle-worker"))
    try:
        await asyncio.wait_for(recovered.wait(), 4)
        async with sessions() as db:
            assert await db.get(WorkerHeartbeat, "idle-worker") is not None
            assert await availability.available(db, settings)
    finally:
        pulse.cancel()
        await asyncio.gather(pulse, return_exceptions=True)
