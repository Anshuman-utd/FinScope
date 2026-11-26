from datetime import timedelta

from sqlalchemy import select

from app.db.session import utcnow
from app.models.entities import CacheEntry, FinancialFact, FinancialMetric
from app.services.sec.client import SECError
from tests.conftest import register


async def test_watchlist_isolation_and_idempotence(stack):
    client, _, _ = stack
    await register(client, "alice@example.com")
    for _ in range(2):
        assert (await client.put("/api/v1/watchlist/test-company")).status_code == 200
    assert len((await client.get("/api/v1/watchlist")).json()) == 1
    await client.post("/api/v1/auth/logout")
    await register(client, "bob@example.com")
    assert (await client.get("/api/v1/watchlist")).json() == []
    await client.delete("/api/v1/watchlist/test-company")
    await client.post("/api/v1/auth/logout")
    await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "a secure test password"},
    )
    assert len((await client.get("/api/v1/watchlist")).json()) == 1
    await client.delete("/api/v1/watchlist/test-company")
    assert (await client.get("/api/v1/watchlist")).json() == []
    assert (await client.put("/api/v1/watchlist/missing")).status_code == 404


async def test_search_is_case_insensitive_and_escapes_wildcards(stack):
    client, _, _ = stack
    await register(client)
    for query in ["test", "SYNTHETIC", "Test Issuer"]:
        response = await client.get("/api/v1/companies/search", params={"q": query})
        assert response.status_code == 200
        assert response.json()["total"] == 1
        assert response.json()["items"][0]["ticker"] == "TEST"
    assert (await client.get("/api/v1/companies/search", params={"q": "%"})).json()["total"] == 0
    assert (await client.get("/api/v1/companies/search?limit=999")).status_code == 422
    assert (await client.get("/api/v1/companies/UNKNOWN")).status_code == 404


async def test_financials_and_filings_contract_and_cache(stack):
    client, sessions, app = stack
    await register(client)
    response = await client.get("/api/v1/companies/TEST/financials")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stale"] is False
    assert data["periods"][-1]["values"]["revenue"]["value"] == "120.00000000"
    assert data["periods"][-1]["fiscal_year"] == 2023
    async with sessions() as db:
        assert await db.scalar(select(FinancialFact))
        assert await db.scalar(select(FinancialMetric))

    async def unavailable(url):
        raise AssertionError("A fresh cache must not make an upstream request")

    app.state.sec.get = unavailable
    assert (await client.get("/api/v1/companies/TEST/financials")).status_code == 200


async def test_filings_source_url(stack):
    client, _, _ = stack
    await register(client)
    response = await client.get("/api/v1/companies/TEST/filings")
    assert response.status_code == 200, response.text
    filing = response.json()["items"][0]
    assert (
        filing["url"]
        == "https://www.sec.gov/Archives/edgar/data/1/000000000124002023/test-20230930.htm"
    )
    assert filing["period_end"] == "2023-09-30"


async def test_stale_fallback_and_no_cache_failure(stack):
    client, sessions, app = stack
    await register(client)
    await client.get("/api/v1/companies/TEST/financials")
    async with sessions() as db:
        entry = await db.get(CacheEntry, "facts:0000000001")
        entry.expires_at = utcnow() - timedelta(seconds=1)
        await db.commit()

    async def unavailable(url):
        raise SECError("Upstream unavailable")

    app.state.sec.get = unavailable
    response = await client.get("/api/v1/companies/TEST/financials")
    assert response.status_code == 200
    assert response.json()["stale"] is True
    assert response.json()["warning"]
    assert (await client.get("/api/v1/companies/TEST/filings")).status_code == 503


async def test_health(stack):
    assert (await stack[0].get("/api/v1/health")).json() == {
        "status": "ok",
        "database": "connected",
    }


async def test_directory_refresh_parsing_and_metadata_upsert(stack):
    client, sessions, app = stack
    await register(client)

    async def directory_response(url):
        return {
            "fields": ["cik", "name", "ticker", "exchange"],
            "data": [
                [1, "Renamed Synthetic Issuer", "TEST", "Updated Exchange"],
                [2, "Another Synthetic Issuer", "OTHER", None],
            ],
        }

    app.state.sec.get = directory_response
    async with sessions() as db:
        entry, stale = await app.state.companies.directory(db, force=True)
        await db.commit()
        assert not stale
        assert entry.payload["data"]
    response = await client.get("/api/v1/companies/search?q=synthetic")
    assert response.json()["total"] == 2
    company = (await client.get("/api/v1/companies/TEST")).json()
    assert company["id"] == "test-company"
    assert company["exchange"] == "Updated Exchange"


async def test_simultaneous_financial_cache_misses_are_coalesced(stack):
    import asyncio

    client, _, app = stack
    await register(client)
    original = app.state.sec.get
    calls = []

    async def counted(url):
        calls.append(url)
        await asyncio.sleep(0.02)
        return await original(url)

    app.state.sec.get = counted
    responses = await asyncio.gather(
        *[client.get("/api/v1/companies/TEST/financials") for _ in range(3)]
    )
    assert all(response.status_code == 200 for response in responses)
    assert len(calls) == 1
