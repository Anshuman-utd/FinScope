import os

import httpx
import pytest
from sqlalchemy import text

from app.ai.groq import GroqProvider
from app.ai.schemas import Plan
from app.core.config import Settings
from app.db.engine import build_engine
from app.rag.embeddings import Embeddings
from app.rag.parser import parse_html
from app.services.sec.client import SECClient

live = pytest.mark.skipif(
    os.getenv("LIVE_PHASE2_TEST") != "1", reason="Opt-in hosted/Groq/embedding integration"
)


@live
async def test_hosted_connection_and_pgvector_readonly():
    from pathlib import Path

    from dotenv import dotenv_values

    value = dotenv_values(Path(__file__).resolve().parents[3] / ".env")["DATABASE_URL"]
    settings = Settings(database_url=value)
    engine = build_engine(settings.database_url)
    try:
        async with engine.connect() as c:
            assert await c.scalar(text("SELECT 1")) == 1
            assert await c.scalar(text("SELECT '[1,0]'::vector <=> '[1,0]'::vector")) == 0
    finally:
        await engine.dispose()


@live
async def test_real_groq_structured_plan():
    provider = GroqProvider(Settings())
    try:
        budget = {"calls": 0, "tokens": 0}
        plan = await provider.structured(
            Plan,
            "Plan research for Apple using annual statements.",
            {"question": "Analyze AAPL revenue over three years"},
            budget,
        )
        assert plan.tickers == ["AAPL"] and budget["tokens"] > 0
    finally:
        await provider.close()


@live
async def test_real_local_embedding_model_dimensions():
    settings = Settings()
    vectors = await Embeddings(settings).encode(["Supply chain risk disclosure"])
    assert len(vectors[0]) == settings.embedding_dimensions


@pytest.mark.skipif(not os.getenv("LIVE_FILING_URL"), reason="Opt-in original SEC HTML retrieval")
async def test_real_sec_html_parser():
    settings = Settings()
    async with httpx.AsyncClient(timeout=settings.sec_timeout, follow_redirects=False) as http:
        content = await SECClient(settings, http).document(os.environ["LIVE_FILING_URL"])
    passages = parse_html(content)
    assert len(passages) > 20 and any("risk" in p.section.lower() for p in passages)
