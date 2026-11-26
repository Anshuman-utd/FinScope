import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest

from app.core.config import Settings
from app.services.sec.client import SECClient, SECError


def settings(**kwargs):
    return Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        sec_user_agent="FinScope test contact@finscope.test",
        **kwargs,
    )


@pytest.mark.parametrize("status", [403, 404, 400])
async def test_no_retry_for_permanent_errors(status):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        with pytest.raises(SECError):
            await SECClient(settings(), http).get(
                "https://data.sec.gov/submissions/CIK0000000001.json"
            )
    assert len(calls) == 1


async def test_retries_retry_after_and_identification(monkeypatch):
    calls = []

    def handler(request):
        calls.append(request)
        return (
            httpx.Response(429, headers={"Retry-After": "2"})
            if len(calls) == 1
            else httpx.Response(200, json={"ok": True})
        )

    sleep = AsyncMock()
    monkeypatch.setattr(asyncio, "sleep", sleep)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = SECClient(settings(), http)
        assert await client.get("https://data.sec.gov/test.json") == {"ok": True}
    assert len(calls) == 2
    assert calls[0].headers["User-Agent"].startswith("FinScope")
    assert any(call.args[0] >= 2 for call in sleep.call_args_list)


async def test_exhausted_transient_retries(monkeypatch):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        with pytest.raises(SECError, match="temporarily unavailable"):
            await SECClient(settings(), http).get("https://data.sec.gov/test.json")
    assert len(requests) == 4


async def test_allowlist_and_missing_contact():
    async with httpx.AsyncClient() as http:
        client = SECClient(settings(), http)
        for url in [
            "http://data.sec.gov/a",
            "https://evil.test/a",
            "https://data.sec.gov.evil.test/a",
        ]:
            with pytest.raises(SECError, match="host"):
                await client.get(url)
        client.settings.sec_user_agent = "FinScope your-real-email@example.com"
        with pytest.raises(SECError, match="contact"):
            await client.get("https://data.sec.gov/test.json")


async def test_rate_limiter_serializes_slots(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr(asyncio, "sleep", sleep)
    async with httpx.AsyncClient() as http:
        client = SECClient(settings(), http)
        await asyncio.gather(client._pace(), client._pace(), client._pace())
    assert sleep.call_args_list[0].args[0] == 0
    assert sleep.call_args_list[1].args[0] > 0


async def test_invalid_json_and_long_retry_after():
    for response in [
        httpx.Response(200, text="not json"),
        httpx.Response(429, headers={"Retry-After": "3600"}),
    ]:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _, result=response: result)
        ) as http:
            with pytest.raises(SECError):
                await SECClient(settings(), http).get("https://data.sec.gov/test.json")


async def test_transport_failure_is_retried(monkeypatch):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.RemoteProtocolError("Disconnected")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        with pytest.raises(SECError, match="temporarily unavailable"):
            await SECClient(settings(), http).get("https://data.sec.gov/test.json")
    assert len(calls) == 4


def test_malformed_directory_and_submission_shapes():
    from app.services.sec.parsing import directory_rows, filing_rows

    with pytest.raises(SECError):
        directory_rows({"fields": ["cik", "ticker", "name", "exchange"], "data": [[1]]})
    with pytest.raises(SECError):
        filing_rows({"filings": {"recent": {"accessionNumber": ["invalid"]}}}, "0000000001")
    record = filing_rows(
        {
            "filings": {
                "recent": {
                    "accessionNumber": ["0000000001-24-002023"],
                    "form": ["10-K"],
                    "filingDate": ["2024-11-01"],
                }
            }
        },
        "0000000001",
    )[0]
    assert record["url"].endswith("-index.html")


async def test_bounded_downloader_does_not_decode_gzip_twice():
    import gzip

    compressed = gzip.compress(b'{"ok":true}')
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, headers={"content-encoding": "gzip"}, content=compressed)
        )
    ) as http:
        assert await SECClient(settings(), http).get("https://data.sec.gov/test.json") == {
            "ok": True
        }
