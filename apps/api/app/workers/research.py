"""Run separately: uv run python -m app.workers.research. One job per worker process."""

import asyncio
from datetime import timedelta
from functools import partial
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.agents.workflow import ResearchWorkflow
from app.ai.groq import AIError, GroqProvider
from app.core.config import get_settings
from app.db.engine import build_engine
from app.db.session import utcnow
from app.models.research import (
    ResearchCheckpoint,
    ResearchEvent,
    ResearchJob,
    ResearchReport,
    ResearchSession,
)
from app.rag.embeddings import Embeddings
from app.rag.service import RetrievalService
from app.services.companies import CompanyService
from app.services.research.availability import forget, presence
from app.services.research.jobs import LeaseLost, claim, distributed_sec_pacer, lease_guard
from app.services.sec.client import SECClient
from app.tools.financial import FinancialTools


async def heartbeat(sessions, settings, info, task):
    while True:
        await asyncio.sleep(min(15, settings.worker_lease_seconds / 3))
        try:
            async with sessions() as db:
                async with db.begin():
                    job = await lease_guard(db, info)
                    job.lease_until = utcnow() + timedelta(seconds=settings.worker_lease_seconds)
        except (LeaseLost, Exception):
            # A disconnected/fenced worker must stop instead of publishing after its lease expires.
            task.cancel()
            return


async def execute(sessions, settings, provider, tools, retrieval, info):
    async with sessions() as db:
        job = await db.get(ResearchJob, info["id"])
        session = await db.get(ResearchSession, info["session_id"])
        saved = await db.get(ResearchCheckpoint, job.id)
        previous = await db.scalar(
            select(ResearchReport)
            .where(ResearchReport.session_id == session.id)
            .order_by(ResearchReport.created_at.desc())
            .limit(1)
        )
        context = (
            {"question": previous.content["question"], "findings": previous.content["findings"][:4]}
            if previous
            else {}
        )
        state = (
            saved.state
            if saved
            else {
                "question": job.question,
                "selected_tickers": session.tickers,
                "prior_context": context,
                "budget": {"calls": 0, "tokens": 0},
            }
        )
        remaining = max(1, settings.research_timeout - (utcnow() - job.started_at).total_seconds())
    workflow = ResearchWorkflow(settings, provider, tools, retrieval, sessions, info)
    result = await asyncio.wait_for(
        workflow.graph.ainvoke(state, {"recursion_limit": 12}), remaining
    )
    async with sessions() as db:
        async with db.begin():
            job = await lease_guard(db, info)
            if "report" not in result:
                raise AIError("Workflow produced no verified report")
            db.add(
                ResearchReport(
                    session_id=job.session_id,
                    job_id=job.id,
                    user_id=job.user_id,
                    title=result["report"]["title"],
                    content=result["report"],
                )
            )
            session = await db.get(ResearchSession, job.session_id)
            session.tickers = result["plan"]["tickers"]
            session.updated_at = utcnow()
            job.status, job.stage, job.completed_at = "completed", "completed", utcnow()
            db.add(
                ResearchEvent(
                    job_id=job.id,
                    stage="completed",
                    kind="completed",
                    message="Verified research report saved",
                    details=result["report"]["usage"],
                )
            )


async def run_one(sessions, settings, provider, tools, retrieval):
    info = await claim(sessions, settings)
    if not info:
        return False
    task = asyncio.create_task(execute(sessions, settings, provider, tools, retrieval, info))
    pulse = asyncio.create_task(heartbeat(sessions, settings, info, task))
    try:
        await task
    except (asyncio.CancelledError, LeaseLost):
        # Shutdown/cancellation leaves the lease available for safe recovery, unless API cancelled.
        if asyncio.current_task().cancelling():
            raise
    except Exception as exc:
        async with sessions() as db:
            async with db.begin():
                try:
                    job = await lease_guard(db, info)
                except LeaseLost:
                    return True
                job.status, job.stage, job.completed_at = "failed", "failed", utcnow()
                job.error = (
                    str(exc)[:400]
                    if isinstance(exc, AIError)
                    else (
                        "Research failed because an upstream service, document, or "
                        "execution limit was unavailable. Retry safely."
                    )
                )
                db.add(
                    ResearchEvent(job_id=job.id, stage="failed", kind="failed", message=job.error)
                )
    finally:
        pulse.cancel()
        await asyncio.gather(pulse, return_exceptions=True)
    return True


async def main():
    settings = get_settings()
    engine = build_engine(settings.database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    provider = GroqProvider(settings)
    async with httpx.AsyncClient(timeout=settings.sec_timeout, follow_redirects=False) as http:
        sec = SECClient(settings, http)
        sec.distributed_pace = partial(
            distributed_sec_pacer, sessions, settings.sec_requests_per_second
        )
        companies = CompanyService(settings, sec)
        retrieval = RetrievalService(settings, sessions, sec, Embeddings(settings))
        tools = FinancialTools(sessions, companies, retrieval)
        worker_id = str(uuid4())
        liveness = asyncio.create_task(presence(sessions, settings, worker_id))
        try:
            while True:
                try:
                    if not await run_one(sessions, settings, provider, tools, retrieval):
                        await asyncio.sleep(2)
                except (SQLAlchemyError, TimeoutError, OSError):
                    # Durable leases survive outages; retry without logging connection strings.
                    await asyncio.sleep(5)
        finally:
            liveness.cancel()
            await asyncio.gather(liveness, return_exceptions=True)
            try:
                async with asyncio.timeout(3):
                    await forget(sessions, worker_id)
            except (SQLAlchemyError, TimeoutError, OSError):
                pass  # A forced exit or database outage is handled by the stale threshold.
            await provider.close()
            await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
