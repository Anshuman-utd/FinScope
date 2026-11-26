"""Opt-in real SEC smoke. Normal CI remains deterministic and network-independent."""

import os

import httpx
import pytest

from app.core.config import Settings
from app.services.financials.normalize import normalize
from app.services.sec.client import SECClient
from app.services.sec.parsing import directory_rows, filing_rows, validate_facts


@pytest.mark.skipif(os.getenv("LIVE_SEC_TEST") != "1", reason="Opt-in live SEC integration")
async def test_live_apple_directory_facts_and_filings():
    settings = Settings()
    settings.require_sec_contact()
    async with httpx.AsyncClient(timeout=settings.sec_timeout, follow_redirects=False) as http:
        client = SECClient(settings, http)
        directory = directory_rows(
            await client.get("https://www.sec.gov/files/company_tickers_exchange.json")
        )
        apple = next(c for c in directory if c["ticker"] == "AAPL")
        cik = apple["cik"]
        payload = await client.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json")
        validate_facts(payload)
        periods = normalize(payload, cik)
        assert 3 <= len(periods) <= 5
        assert periods[-1].values["revenue"].value > 0
        assert (
            periods[-1]
            .values["revenue"]
            .provenance["url"]
            .startswith("https://www.sec.gov/Archives/")
        )
        submissions = await client.get(f"https://data.sec.gov/submissions/CIK{cik}.json")
        filings = filing_rows(submissions, cik)
        assert any(f["form"] == "10-K" for f in filings)
        assert all(f["url"].startswith("https://www.sec.gov/Archives/") for f in filings)
