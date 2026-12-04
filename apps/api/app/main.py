import json
import logging
from contextlib import asynccontextmanager
from functools import partial
from time import monotonic
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.exceptions import HTTPException

from app.api.v1 import auth, companies, research, watchlist
from app.core.config import Settings, get_settings
from app.db.engine import build_engine
from app.db.session import get_db
from app.rag.embeddings import Embeddings
from app.rag.service import RetrievalService
from app.schemas.contracts import HealthOut
from app.services.companies import CompanyService
from app.services.research.jobs import distributed_sec_pacer
from app.services.sec.client import SECClient, SECError
from app.tools.financial import FinancialTools

logger = logging.getLogger("finscope")


class JSONFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps(
            {
                "level": record.levelname,
                "event": record.getMessage(),
                **{
                    key: getattr(record, key)
                    for key in ("request_id", "method", "status", "duration_ms", "cache_key")
                    if hasattr(record, key)
                },
            }
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        handler = logging.StreamHandler()
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        engine = build_engine(config.database_url, pool_pre_ping=True)
        app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
        app.state.settings = config
        async with httpx.AsyncClient(
            timeout=config.sec_timeout,
            follow_redirects=False,
            limits=httpx.Limits(max_connections=5),
        ) as http:
            app.state.sec = SECClient(config, http)
            app.state.companies = CompanyService(config, app.state.sec)
            app.state.sec.distributed_pace = (
                partial(distributed_sec_pacer, app.state.sessions, config.sec_requests_per_second)
                if config.environment != "test"
                else None
            )
            app.state.retrieval = RetrievalService(
                config, app.state.sessions, app.state.sec, Embeddings(config)
            )
            app.state.financial_tools = FinancialTools(
                app.state.sessions, app.state.companies, app.state.retrieval
            )
            try:
                yield
            finally:
                await engine.dispose()
                logger.removeHandler(handler)

    app = FastAPI(title="FinScope API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[config.web_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type", "X-FinScope-Request"],
    )

    @app.middleware("http")
    async def security(request: Request, call_next):
        request_id, started = uuid4().hex, monotonic()
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            if (
                request.headers.get("origin") != config.web_origin
                or request.headers.get("x-finscope-request") != "1"
            ):
                return JSONResponse(
                    {"detail": "Request origin verification failed"}, status_code=403
                )
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "status": response.status_code,
                "duration_ms": round((monotonic() - started) * 1000),
            },
        )
        return response

    @app.exception_handler(SECError)
    async def sec_error(request: Request, exc: SECError):
        return JSONResponse({"detail": exc.message}, status_code=exc.status)

    @app.exception_handler(TimeoutError)
    @app.exception_handler(OSError)
    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.error("database_unavailable")
        return JSONResponse(
            {"detail": "Database unavailable. Please try again shortly."}, status_code=503
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return JSONResponse(
            {"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Never echo submitted passwords or other input values in validation responses.
        errors = [
            {"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()
        ]
        return JSONResponse({"detail": "Check your input", "errors": errors}, status_code=422)

    @app.get("/api/v1/health", response_model=HealthOut, tags=["Health"])
    async def health(db: AsyncSession = Depends(get_db, scope="function")):
        await db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}

    for router in (auth.router, companies.router, watchlist.router, research.router):
        app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
