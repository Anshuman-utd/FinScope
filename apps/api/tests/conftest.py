import os
from datetime import timedelta
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

from app.core.config import Settings  # noqa: E402
from app.db.session import Base, utcnow  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.entities import CacheEntry, Company  # noqa: E402
from app.models.research import WorkerHeartbeat  # noqa: E402

HEADERS = {"Origin": "http://localhost:3000", "X-FinScope-Request": "1"}


def fact(value, year=2023, **overrides):
    return {
        "start": f"{year - 1}-10-01",
        "end": f"{year}-09-30",
        "val": value,
        "accn": f"0000000001-24-{year:06}",
        "fy": year,
        "fp": "FY",
        "form": "10-K",
        "filed": f"{year}-11-01",
        **overrides,
    }


@pytest.fixture
def facts():
    # Synthetic issuer; SEC-shaped deterministic edge-case fixture, never application seed data.
    concepts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": [fact(100, 2022), fact(120)],
        "NetIncomeLoss": [fact(10, 2022), fact(18)],
        "OperatingIncomeLoss": [fact(24)],
        "NetCashProvidedByUsedInOperatingActivities": [fact(30)],
        "PaymentsToAcquirePropertyPlantAndEquipment": [fact(5)],
        "Assets": [fact(200, 2022), fact(240)],
        "Liabilities": [fact(100)],
        "StockholdersEquity": [fact(140)],
    }
    for name in ("Assets", "Liabilities", "StockholdersEquity"):
        for row in concepts[name]:
            row.pop("start", None)
    return {
        "cik": 1,
        "entityName": "Synthetic Test Issuer",
        "facts": {"us-gaap": {tag: {"units": {"USD": rows}} for tag, rows in concepts.items()}},
    }


@pytest.fixture
async def stack(tmp_path, facts):
    url = os.getenv("TEST_DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path}/test.db")
    if "postgresql" in url and not url.rsplit("/", 1)[-1].split("?")[0].endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL must target a disposable database ending in _test")
    settings = Settings(
        database_url=url, environment="test", sec_user_agent="FinScope Test contact@finscope.test"
    )
    admin_engine = create_async_engine(url)
    schema = f"test_{uuid4().hex}" if "postgresql" in url else None
    if schema:
        async with admin_engine.begin() as conn:
            await conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = create_async_engine(url, connect_args={"server_settings": {"search_path": schema}})
    else:
        engine = admin_engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as db:
        db.add(WorkerHeartbeat(worker_id="test-worker", last_seen=utcnow()))
        db.add(
            Company(
                id="test-company",
                ticker="TEST",
                cik="0000000001",
                name="Synthetic Test Issuer",
                exchange="TEST EXCHANGE",
            )
        )
        db.add(
            CacheEntry(
                key="directory",
                payload={},
                fetched_at=utcnow(),
                expires_at=utcnow() + timedelta(days=1),
            )
        )
        await db.commit()

    def upstream(request):
        if "companyfacts" in str(request.url):
            return httpx.Response(200, json=facts)
        if "submissions" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "sicDescription": "Test industry",
                    "filings": {
                        "recent": {
                            "accessionNumber": ["0000000001-24-002023"],
                            "form": ["10-K"],
                            "filingDate": ["2023-11-01"],
                            "reportDate": ["2023-09-30"],
                            "primaryDocument": ["test-20230930.htm"],
                        }
                    },
                },
            )
        return httpx.Response(500)

    app = create_app(settings)
    async with app.router.lifespan_context(app):
        app.state.sessions = sessions
        app.state.financial_tools.sessions = sessions
        app.state.retrieval.sessions = sessions
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as sec:
            app.state.sec.client = sec
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS
            ) as client:
                yield client, sessions, app
    if schema:
        await engine.dispose()
        async with admin_engine.begin() as conn:
            await conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    else:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await admin_engine.dispose()


async def register(client, email="researcher@example.com"):
    return await client.post(
        "/api/v1/auth/register",
        json={"name": "Researcher", "email": email, "password": "a secure test password"},
    )
