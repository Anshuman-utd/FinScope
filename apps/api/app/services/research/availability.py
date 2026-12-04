"""Database-clock liveness; worker identity never leaves this service."""

import asyncio
from datetime import UTC, timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError

from app.models.research import WorkerHeartbeat

UNAVAILABLE = (
    "AI Research is temporarily unavailable. You can still explore companies, "
    "review financial data, and access saved research reports."
)
POLL_SECONDS = 15


async def database_time(db):
    now = await db.scalar(select(func.current_timestamp()))
    return now.astimezone(UTC).replace(tzinfo=None) if now.tzinfo else now


async def available(db, settings) -> bool:
    # DB time avoids application/worker host clock skew. A failed read never means online.
    async with asyncio.timeout(5):
        now = await database_time(db)
        return bool(
            await db.scalar(
                select(WorkerHeartbeat.worker_id)
                .where(
                    WorkerHeartbeat.last_seen
                    > now - timedelta(seconds=settings.worker_stale_seconds)
                )
                .limit(1)
            )
        )


async def require_worker(db, settings):
    if not await available(db, settings):
        raise HTTPException(503, UNAVAILABLE, headers={"Retry-After": str(POLL_SECONDS)})


async def touch(sessions, worker_id):
    async with sessions() as db, db.begin():
        now = await database_time(db)
        insert = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
        stmt = insert(WorkerHeartbeat).values(worker_id=worker_id, last_seen=now)
        await db.execute(
            stmt.on_conflict_do_update(
                index_elements=[WorkerHeartbeat.worker_id], set_={"last_seen": now}
            )
        )
        # Expired liveness records have no relationship to jobs, reports or leases.
        await db.execute(
            delete(WorkerHeartbeat).where(WorkerHeartbeat.last_seen < now - timedelta(days=1))
        )


async def forget(sessions, worker_id):
    async with sessions() as db, db.begin():
        await db.execute(delete(WorkerHeartbeat).where(WorkerHeartbeat.worker_id == worker_id))


async def presence(sessions, settings, worker_id):
    """Independent task runs during idle polling and job execution, and recovers after outages."""
    while True:
        try:
            async with asyncio.timeout(min(10, settings.worker_heartbeat_seconds)):
                await touch(sessions, worker_id)
        except (SQLAlchemyError, TimeoutError, OSError):
            # Keep retrying without logging credentials. Old records naturally become stale.
            pass
        await asyncio.sleep(settings.worker_heartbeat_seconds)
