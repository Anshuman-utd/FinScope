from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select, text

from app.db.session import utcnow
from app.models.entities import User
from app.models.research import ResearchCheckpoint, ResearchEvent, ResearchJob, ResearchSession
from app.services.research.availability import require_worker

ACTIVE = {"queued", "running"}
TERMINAL = {"completed", "failed", "cancelled"}


async def owned(db, model, identifier: str, user_id: str):
    row = await db.scalar(select(model).where(model.id == identifier, model.user_id == user_id))
    if row is None:
        raise HTTPException(404, "Research record not found")
    return row


async def enqueue(db, user_id: str, session: ResearchSession, question: str, key: str, settings):
    # Per-user row lock makes quota and idempotency checks atomic on PostgreSQL.
    await db.scalar(select(User).where(User.id == user_id).with_for_update())
    existing = await db.scalar(
        select(ResearchJob).where(
            ResearchJob.session_id == session.id, ResearchJob.idempotency_key == key
        )
    )
    if existing:
        return existing
    await require_worker(db, settings)
    count = await db.scalar(
        select(func.count())
        .select_from(ResearchJob)
        .where(ResearchJob.user_id == user_id, ResearchJob.status.in_(ACTIVE))
    )
    if count >= settings.max_jobs_per_user:
        raise HTTPException(
            429, "Your research job limit is reached. Finish or cancel a running job."
        )
    running = await db.scalar(
        select(ResearchJob).where(
            ResearchJob.session_id == session.id, ResearchJob.status.in_(ACTIVE)
        )
    )
    if running:
        raise HTTPException(409, "This session already has an active job")
    job = ResearchJob(
        session_id=session.id, user_id=user_id, question=question, idempotency_key=key
    )
    db.add(job)
    await db.flush()
    db.add(
        ResearchEvent(
            job_id=job.id, stage="queued", kind="queued", message="Research queued for the worker"
        )
    )
    session.updated_at = utcnow()
    return job


async def claim(sessions, settings):
    async with sessions() as db:
        async with db.begin():
            job = await db.scalar(
                select(ResearchJob)
                .where(
                    or_(
                        ResearchJob.status == "queued",
                        and_(ResearchJob.status == "running", ResearchJob.lease_until < utcnow()),
                    )
                )
                .order_by(ResearchJob.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if not job:
                return None
            if job.attempts >= settings.worker_max_attempts:
                job.status, job.error, job.completed_at = (
                    "failed",
                    "Retry limit reached after worker interruption",
                    utcnow(),
                )
                db.add(
                    ResearchEvent(job_id=job.id, stage="failed", kind="failed", message=job.error)
                )
                return None
            job.status, job.attempts = "running", job.attempts + 1
            job.lease_owner = str(uuid4())
            job.lease_until = utcnow() + timedelta(seconds=settings.worker_lease_seconds)
            job.started_at = job.started_at or utcnow()
            db.add(
                ResearchEvent(
                    job_id=job.id,
                    stage="started",
                    kind="started",
                    message="Worker claimed research",
                )
            )
            await db.flush()
            return {
                "id": job.id,
                "owner": job.lease_owner,
                "session_id": job.session_id,
                "user_id": job.user_id,
            }


async def lease_guard(db, claim_info):
    job = await db.scalar(
        select(ResearchJob).where(ResearchJob.id == claim_info["id"]).with_for_update()
    )
    if (
        not job
        or job.status != "running"
        or job.lease_owner != claim_info["owner"]
        or job.lease_until < utcnow()
    ):
        raise LeaseLost()
    return job


class LeaseLost(Exception):
    pass


async def checkpoint(sessions, claim_info, state, next_node, stage, message, details=None):
    async with sessions() as db:
        async with db.begin():
            job = await lease_guard(db, claim_info)
            row = await db.get(ResearchCheckpoint, job.id)
            if row:
                row.state, row.next_node = state, next_node
            else:
                db.add(ResearchCheckpoint(job_id=job.id, state=state, next_node=next_node))
            job.stage = stage
            db.add(
                ResearchEvent(
                    job_id=job.id,
                    stage=stage,
                    kind="progress",
                    message=message,
                    details=details or {},
                )
            )


async def distributed_sec_pacer(sessions, rate: float):
    # Advisory xact lock holds the spacing interval across API + worker processes.
    import asyncio

    async with sessions() as db:
        async with db.begin():
            if db.bind.dialect.name == "postgresql":
                await db.execute(text("SELECT pg_advisory_xact_lock(734901234)"))
                await asyncio.sleep(1 / rate)


async def emit_event(sessions, info, stage, kind, message, details=None):
    async with sessions() as db:
        async with db.begin():
            job = await lease_guard(db, info)
            db.add(
                ResearchEvent(
                    job_id=job.id, stage=stage, kind=kind, message=message, details=details or {}
                )
            )
