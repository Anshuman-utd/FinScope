import asyncio
import json
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.schemas import ComparisonInput, ResearchInput
from app.db.session import get_db, utcnow
from app.models.entities import User
from app.models.research import ResearchEvent, ResearchJob, ResearchReport, ResearchSession
from app.services.auth import current_user
from app.services.research.availability import POLL_SECONDS, available
from app.services.research.exports import markdown, pdf
from app.services.research.jobs import ACTIVE, TERMINAL, enqueue, owned

router = APIRouter(prefix="/research", tags=["Research"])


class AvailabilityOut(BaseModel):
    status: Literal["available", "unavailable"]
    retry_after_seconds: int = POLL_SECONDS


@router.get("/availability", response_model=AvailabilityOut)
async def availability(
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    response.headers["Cache-Control"] = "no-store"
    online = await available(db, request.app.state.settings)
    return AvailabilityOut(status="available" if online else "unavailable")


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    question: str
    tickers: list[str]
    created_at: datetime
    updated_at: datetime
    latest_status: str | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    session_id: str
    question: str
    status: str
    stage: str
    attempts: int
    error: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    session_id: str
    job_id: str
    title: str
    content: dict[str, Any]
    created_at: datetime


@router.post("/sessions", status_code=201)
async def create(
    body: ResearchInput,
    request: Request,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    await db.scalar(select(User).where(User.id == user.id).with_for_update())
    # Idempotent session creation for browser retries using a user-scoped key across jobs.
    existing = await db.scalar(
        select(ResearchJob).where(
            ResearchJob.user_id == user.id, ResearchJob.idempotency_key == body.idempotency_key
        )
    )
    if existing:
        session = await owned(db, ResearchSession, existing.session_id, user.id)
        return {
            "session": SessionOut.model_validate(session),
            "job": JobOut.model_validate(existing),
        }
    session = ResearchSession(
        user_id=user.id, title=body.question[:150], question=body.question, tickers=body.tickers
    )
    db.add(session)
    await db.flush()
    job = await enqueue(
        db, user.id, session, body.question, body.idempotency_key, request.app.state.settings
    )
    return {"session": SessionOut.model_validate(session), "job": JobOut.model_validate(job)}


@router.get("/sessions", response_model=list[SessionOut])
async def sessions(
    q: str = Query("", max_length=100),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=50),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    rows = (
        await db.scalars(
            select(ResearchSession)
            .where(
                ResearchSession.user_id == user.id,
                ResearchSession.title.ilike("%" + q.replace("%", "\\%").replace("_", "\\_") + "%"),
            )
            .order_by(ResearchSession.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )
    ).all()
    ids = [row.id for row in rows]
    jobs = (
        (
            await db.scalars(
                select(ResearchJob)
                .where(ResearchJob.session_id.in_(ids))
                .order_by(ResearchJob.created_at.desc())
            )
        ).all()
        if ids
        else []
    )
    statuses = {}
    for job in jobs:
        statuses.setdefault(job.session_id, job.status)
    return [
        {**SessionOut.model_validate(row).model_dump(), "latest_status": statuses.get(row.id)}
        for row in rows
    ]


@router.get("/sessions/{session_id}")
async def session_detail(
    session_id: str,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    session = await owned(db, ResearchSession, session_id, user.id)
    jobs = (
        await db.scalars(
            select(ResearchJob)
            .where(ResearchJob.session_id == session.id)
            .order_by(ResearchJob.created_at)
            .limit(100)
        )
    ).all()
    reports = (
        await db.scalars(
            select(ResearchReport)
            .where(ResearchReport.session_id == session.id)
            .order_by(ResearchReport.created_at.desc())
            .limit(20)
        )
    ).all()
    return {
        "session": SessionOut.model_validate(session),
        "jobs": [JobOut.model_validate(j) for j in jobs],
        "reports": [ReportOut.model_validate(r) for r in reports],
    }


@router.post("/sessions/{session_id}/jobs", response_model=JobOut, status_code=202)
async def followup(
    session_id: str,
    body: ResearchInput,
    request: Request,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    session = await owned(db, ResearchSession, session_id, user.id)
    if body.tickers and body.tickers != session.tickers:
        raise HTTPException(422, "Create a new session to change company coverage")
    return await enqueue(
        db, user.id, session, body.question, body.idempotency_key, request.app.state.settings
    )


@router.delete("/sessions/{session_id}")
async def remove(
    session_id: str,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    session = await owned(db, ResearchSession, session_id, user.id)
    if await db.scalar(
        select(ResearchJob).where(
            ResearchJob.session_id == session.id, ResearchJob.status.in_(ACTIVE)
        )
    ):
        raise HTTPException(409, "Cancel active jobs before deleting this session")
    await db.execute(delete(ResearchSession).where(ResearchSession.id == session.id))
    return {"message": "Research session deleted"}


@router.get("/jobs/{job_id}", response_model=JobOut)
async def job_detail(
    job_id: str,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    return await owned(db, ResearchJob, job_id, user.id)


@router.post("/jobs/{job_id}/cancel", response_model=JobOut)
async def cancel(
    job_id: str,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    job = await db.scalar(
        select(ResearchJob)
        .where(ResearchJob.id == job_id, ResearchJob.user_id == user.id)
        .with_for_update()
    )
    if not job:
        raise HTTPException(404, "Research job not found")
    if job.status in ACTIVE:
        job.status, job.stage, job.completed_at = "cancelled", "cancelled", utcnow()
        db.add(
            ResearchEvent(
                job_id=job.id, stage="cancelled", kind="cancelled", message="Cancelled by user"
            )
        )
    return job


@router.get("/jobs/{job_id}/events")
async def events(
    job_id: str,
    request: Request,
    after: int = Query(0, ge=0),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    await owned(db, ResearchJob, job_id, user.id)
    try:
        cursor = max(after, int(request.headers.get("last-event-id", "0")))
    except ValueError:
        raise HTTPException(422, "Invalid event cursor") from None
    owner = user.id
    sessions = request.app.state.sessions

    async def stream():
        nonlocal cursor
        for _ in range(300):
            if await request.is_disconnected():
                return
            async with sessions() as session:
                job = await session.get(ResearchJob, job_id)
                if not job or job.user_id != owner:
                    return
                rows = (
                    await session.scalars(
                        select(ResearchEvent)
                        .where(ResearchEvent.job_id == job_id, ResearchEvent.id > cursor)
                        .order_by(ResearchEvent.id)
                        .limit(100)
                    )
                ).all()
                terminal = job.status in TERMINAL
            for e in rows:
                cursor = e.id
                data = {
                    "id": e.id,
                    "stage": e.stage,
                    "kind": e.kind,
                    "message": e.message,
                    "details": e.details,
                    "created_at": e.created_at.isoformat(),
                }
                yield f"id: {e.id}\nevent: progress\ndata: {json.dumps(data)}\n\n"
            if terminal and len(rows) < 100:
                return
            yield ": keepalive\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@router.get("/reports", response_model=list[ReportOut])
async def reports(
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=50),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    return (
        await db.scalars(
            select(ResearchReport)
            .where(ResearchReport.user_id == user.id)
            .order_by(ResearchReport.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
    ).all()


@router.get("/reports/{report_id}", response_model=ReportOut)
async def report_detail(
    report_id: str,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    return await owned(db, ResearchReport, report_id, user.id)


@router.get("/reports/{report_id}/export")
async def export(
    report_id: str,
    format: str = Query("markdown", pattern="^(markdown|pdf)$"),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    report = await owned(db, ResearchReport, report_id, user.id)
    content = await asyncio.to_thread(pdf, report) if format == "pdf" else markdown(report).encode()
    return Response(
        content,
        media_type="application/pdf" if format == "pdf" else "text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="finscope-'
            f'{report.id}.{format if format == "pdf" else "md"}"'
        },
    )


@router.post("/compare")
async def compare(body: ComparisonInput, request: Request, user: User = Depends(current_user)):
    return await request.app.state.financial_tools.compare(body)
