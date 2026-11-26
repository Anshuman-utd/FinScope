from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.ai.groq import AIError, GroqProvider
from app.ai.schemas import Draft, Plan, ToolArgs
from app.core.config import Settings
from app.db.engine import build_engine
from app.db.session import utcnow
from app.models.research import ResearchCheckpoint, ResearchJob
from app.rag.embeddings import cosine
from app.rag.parser import chunk_passages, parse_html
from app.services.research.jobs import LeaseLost, claim, lease_guard
from app.tools.financial import FinancialTools, comparison, financial_evidence
from app.workers.research import run_one
from tests.conftest import register


def body(key="request-12345678"):
    return {
        "question": "Analyze TEST annual revenue trends",
        "tickers": ["TEST"],
        "idempotency_key": key,
    }


async def test_create_idempotence_ownership_and_protection(stack):
    client, _, _ = stack
    assert (await client.post("/api/v1/research/sessions", json=body())).status_code == 401
    await register(client)
    first = await client.post("/api/v1/research/sessions", json=body())
    assert first.status_code == 201, first.text
    second = await client.post("/api/v1/research/sessions", json=body())
    assert first.json()["session"]["id"] == second.json()["session"]["id"]
    sid, jid = first.json()["session"]["id"], first.json()["job"]["id"]
    assert (await client.get("/api/v1/research/sessions")).json()[0]["id"] == sid
    await client.post("/api/v1/auth/logout")
    await register(client, "other@example.com")
    for path in [f"/sessions/{sid}", f"/jobs/{jid}", f"/jobs/{jid}/events"]:
        assert (await client.get("/api/v1/research" + path)).status_code == 404
    assert (await client.post(f"/api/v1/research/jobs/{jid}/cancel")).status_code == 404


async def test_cancel_events_followup_and_quota(stack):
    client, _, _ = stack
    await register(client)
    assert (
        await client.post("/api/v1/research/sessions", json={**body(), "tickers": ["../evil"]})
    ).status_code == 422
    created = (await client.post("/api/v1/research/sessions", json=body())).json()
    jid, sid = created["job"]["id"], created["session"]["id"]
    assert (await client.delete(f"/api/v1/research/sessions/{sid}")).status_code == 409
    assert (await client.post(f"/api/v1/research/jobs/{jid}/cancel")).json()[
        "status"
    ] == "cancelled"
    response = await client.get(f"/api/v1/research/jobs/{jid}/events")
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "Cancelled by user" in response.text
    assert (await client.get(f"/api/v1/research/jobs/{jid}/events?after=999999")).text == ""
    followup = await client.post(
        f"/api/v1/research/sessions/{sid}/jobs", json=body("followup-123456")
    )
    assert followup.status_code == 202
    assert (
        await client.post(f"/api/v1/research/sessions/{sid}/jobs", json=body("followup-123456"))
    ).json()["id"] == followup.json()["id"]
    assert (
        await client.post("/api/v1/research/sessions", json=body("second-job-1234"))
    ).status_code == 201
    assert (
        await client.post("/api/v1/research/sessions", json=body("third-job-1234"))
    ).status_code == 429


async def test_lease_recovery_and_fencing(stack):
    client, sessions, app = stack
    await register(client)
    await client.post("/api/v1/research/sessions", json=body())
    first = await claim(sessions, app.state.settings)
    assert first and await claim(sessions, app.state.settings) is None
    async with sessions() as db:
        job = await db.get(ResearchJob, first["id"])
        job.lease_until = utcnow() - timedelta(seconds=1)
        await db.commit()
    second = await claim(sessions, app.state.settings)
    assert second["owner"] != first["owner"]
    async with sessions() as db:
        with pytest.raises(LeaseLost):
            await lease_guard(db, first)
    async with sessions() as db:
        job = await db.get(ResearchJob, first["id"])
        job.lease_until = utcnow() - timedelta(seconds=1)
        await db.commit()
    assert await claim(sessions, app.state.settings) is None
    assert (await client.get(f"/api/v1/research/jobs/{first['id']}")).json()["status"] == "failed"


class FakeProvider:
    def __init__(self, numerical=False):
        self.numerical = numerical

    async def structured(self, schema, system, payload, budget):
        budget["calls"] += 1
        budget["tokens"] += 50
        if schema is Plan:
            return Plan(
                tickers=["TEST"],
                years=3,
                fiscal_years=[],
                needs_documents=False,
                filing_form="10-K",
                search_queries=[],
                tasks=["Read financials"],
                clarification="",
            )
        return Draft(
            title="Synthetic test report",
            findings=[
                {
                    "text": "Revenue grew 999 percent"
                    if self.numerical
                    else "Reported revenue increased across available periods.",
                    "evidence_ids": [payload["evidence"][0]["id"]],
                    "kind": "interpretation",
                }
            ],
            limitations=[],
        )

    async def completion(self, messages, budget, **options):
        budget["calls"] += 1
        budget["tokens"] += 10
        return {
            "tool_calls": [{"function": {"name": "arbitrary_sql", "arguments": "invalid json"}}]
        }


@pytest.mark.parametrize("numerical", [False, True])
async def test_real_graph_report_checkpoints_and_exports(stack, numerical):
    client, sessions, app = stack
    await register(client)
    created = (await client.post("/api/v1/research/sessions", json=body())).json()
    retrieval = SimpleNamespace(search=AsyncMock(return_value=[]))
    tools = FinancialTools(sessions, app.state.companies, retrieval)
    assert await run_one(sessions, app.state.settings, FakeProvider(numerical), tools, retrieval)
    result = (await client.get("/api/v1/research/sessions/" + created["session"]["id"])).json()
    assert result["jobs"][0]["status"] == "completed", result
    report = result["reports"][0]
    assert bool(report["content"]["findings"]) is not numerical
    assert (
        report["content"]["financials"][0]["periods"][-1]["values"]["revenue"]["value"]
        == "120.00000000"
    )
    async with sessions() as db:
        checkpoint = await db.get(ResearchCheckpoint, created["job"]["id"])
        assert checkpoint.next_node == "done"
    download = await client.get(f"/api/v1/research/reports/{report['id']}/export")
    assert "120.00000000" in download.text
    assert "Deterministic period comparisons" in download.text
    assert report["content"]["comparison"][0]["revenue_change_percent"] in download.text
    pdf = await client.get(f"/api/v1/research/reports/{report['id']}/export?format=pdf")
    assert pdf.content.startswith(b"%PDF")
    await client.post("/api/v1/auth/logout")
    await register(client, "outsider@example.com")
    assert (await client.get(f"/api/v1/research/reports/{report['id']}")).status_code == 404


async def test_tool_restrictions_and_comparison(stack):
    _, sessions, app = stack
    tools = FinancialTools(sessions, app.state.companies, None)
    assert not (await tools.execute("shell", {}, ["TEST"])).ok
    assert not (await tools.execute("get_financial_statements", {"ticker": "OTHER"}, ["TEST"])).ok
    assert not (await tools.execute("get_financial_statements", {"ticker": "../evil"}, ["TEST"])).ok
    snapshot = await tools.statements(ToolArgs(ticker="TEST"))
    assert float(comparison([snapshot])["calculations"][0]["revenue_change_percent"]) == 20
    ids = [e["id"] for e in financial_evidence([snapshot])]
    assert ids == [e["id"] for e in financial_evidence([snapshot])]


def test_parser_tables_sections_and_boundaries():
    raw = (
        b'<script>bad()</script><div style="display:none">hidden</div>'
        b"<h2>Item 1A. Risk Factors</h2><p>Supply concentration may disrupt production.</p>"
        b"<table><tr><td>2023</td><td>100</td></tr></table>"
    )
    passages = parse_html(raw)
    assert any("Risk Factors" in p.section for p in passages)
    assert any("2023 | 100" in p.text for p in passages)
    assert all("bad()" not in p.text and "hidden" not in p.text for p in passages)
    assert all(len(c.text) <= 50 for c in chunk_passages(passages, 50))
    assert cosine([1, 0], [1, 0]) == 1 and cosine([0, 0], [1, 0]) == 0 and cosine([1], [1, 2]) == 0


async def test_groq_schema_repair_and_budget():
    provider = GroqProvider(
        Settings(database_url="sqlite+aiosqlite:///:memory:", groq_api_key="test")
    )
    try:
        original = provider.completion
        with pytest.raises(AIError, match="call budget"):
            await original([], dict(calls=100, tokens=0))
        provider.completion = AsyncMock(side_effect=[{"content": "{}"}, {"content": "{}"}])
        with pytest.raises(AIError, match="schema validation"):
            await provider.structured(Plan, "test", {}, dict(calls=0, tokens=0))
        assert provider.completion.await_count == 2
    finally:
        await provider.close()


def test_safe_database_url_conversion():
    settings = Settings(database_url="postgres://user:password@localhost/db?sslmode=disable")
    assert settings.database_url.startswith("postgresql+asyncpg://")
    engine = build_engine(settings.database_url)
    assert "sslmode" not in engine.url.query
    with pytest.raises(ValueError, match="TLS"):
        build_engine("postgresql://u:p@hosted.invalid/db?sslmode=disable")


async def test_groq_rate_limit_and_budget_reservation(monkeypatch):
    import asyncio

    import groq
    import httpx

    provider = GroqProvider(
        Settings(database_url="sqlite+aiosqlite:///:memory:", groq_api_key="test")
    )
    provider.before_call = AsyncMock()
    response = httpx.Response(
        429,
        headers={"retry-after": "300"},
        request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
    )
    provider.client.chat.completions.create = AsyncMock(
        side_effect=groq.RateLimitError("rate limited", response=response, body={})
    )
    budget = {"calls": 0, "tokens": 0}
    try:
        with pytest.raises(AIError, match="cooldown"):
            await provider.completion([], budget)
        assert (
            budget["calls"] == 1 and budget["tokens"] > 0 and provider.before_call.await_count == 1
        )
        monkeypatch.setattr(asyncio, "sleep", AsyncMock())
        provider.client.chat.completions.create = AsyncMock(
            side_effect=groq.APIConnectionError(request=response.request)
        )
        with pytest.raises(AIError, match="temporarily"):
            await provider.completion([], {"calls": 0, "tokens": 0})
        assert provider.client.chat.completions.create.await_count == 3
    finally:
        await provider.close()


async def test_resumes_persisted_graph_without_repeating_planning(stack):
    client, sessions, app = stack
    await register(client)
    created = (await client.post("/api/v1/research/sessions", json=body())).json()
    tools = FinancialTools(sessions, app.state.companies, None)
    snapshot = await tools.statements(ToolArgs(ticker="TEST"))
    state = {
        "question": body()["question"],
        "selected_tickers": ["TEST"],
        "prior_context": {},
        "plan": Plan(
            tickers=["TEST"],
            years=3,
            fiscal_years=[],
            needs_documents=False,
            filing_form="10-K",
            search_queries=[],
            tasks=["Financial analysis"],
            clarification="",
        ).model_dump(),
        "financials": [snapshot],
        "evidence": financial_evidence([snapshot]),
        "comparison": comparison([snapshot]),
        "budget": {"calls": 2, "tokens": 100},
        "limitations": [],
        "tool_calls": 1,
        "next_node": "generate",
    }
    async with sessions() as db:
        db.add(ResearchCheckpoint(job_id=created["job"]["id"], state=state, next_node="generate"))
        await db.commit()
    provider = FakeProvider()
    provider.completion = AsyncMock(side_effect=AssertionError("Tool selection must not repeat"))
    assert await run_one(sessions, app.state.settings, provider, tools, None)
    detail = (await client.get("/api/v1/research/sessions/" + created["session"]["id"])).json()
    assert detail["jobs"][0]["status"] == "completed" and provider.completion.await_count == 0


def test_footer_filter_keeps_substantive_risk_passages():
    raw = (
        b"<h2>Item 1A. Risk Factors</h2><table><tr><td>Apple Inc.</td>"
        b"<td>2026 Form 10-K</td><td>15</td></tr></table>"
        b"<p>Supply chain concentration may disrupt the delivery of critical components "
        b"to customers.</p>"
    )
    chunks = chunk_passages(parse_html(raw))
    assert not any("2026 Form 10-K" in c.text for c in chunks)
    assert any("Supply chain concentration" in c.text for c in chunks)


async def test_document_ingestion_dedup_and_retrieval_filters(stack):
    from datetime import date

    from sqlalchemy import func, select

    from app.models.entities import Filing
    from app.models.research import FilingChunk, FilingDocument
    from app.rag.service import RetrievalService

    client, sessions, app = stack
    settings = app.state.settings.model_copy(
        update={"embedding_model": "test-only", "embedding_dimensions": 3, "vector_enabled": False}
    )

    class FakeEmbeddings:
        async def encode(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    raw = (
        b"<h2>Item 1A. Risk Factors</h2><p>Supply chain concentration could disrupt delivery "
        b"of critical components and harm the company operating results.</p>"
    )
    sec = SimpleNamespace(document=AsyncMock(return_value=raw))
    service = RetrievalService(settings, sessions, sec, FakeEmbeddings())
    async with sessions() as db:
        db.add(
            Filing(
                id="test-filing",
                company_id="test-company",
                form="10-K",
                accession="0000000001-24-002023",
                filed=date(2023, 11, 1),
                period_end=date(2023, 9, 30),
                url="https://www.sec.gov/Archives/edgar/data/1/000000000124002023/test.htm",
            )
        )
        await db.commit()
    first = await service.ingest("test-filing")
    async with sessions() as db:
        initial_count = await db.scalar(select(func.count()).select_from(FilingChunk))
    second = await service.ingest("test-filing")
    assert first == second and sec.document.await_count == 1
    evidence = await service.search("test-company", "Supply chain concentration", "10-K", [2023], 5)
    assert evidence and "Supply chain" in evidence[0]["text"]
    assert evidence[0]["document_id"] == first and evidence[0]["checksum"]
    assert not await service.search("different-company", "Supply chain", "10-K", [2023], 5)
    assert not await service.search("test-company", "Supply chain", "10-Q", [2023], 5)
    assert not await service.search("test-company", "Supply chain", "10-K", [2022], 5)
    async with sessions() as db:
        assert await db.scalar(select(func.count()).select_from(FilingChunk)) == initial_count
        assert (await db.get(FilingDocument, first)).status == "completed"


def test_cashflow_growth_uses_existing_annual_calculator(facts):
    from app.services.financials.normalize import normalize
    from tests.conftest import fact

    facts["facts"]["us-gaap"]["NetCashProvidedByUsedInOperatingActivities"]["units"]["USD"].append(
        fact(20, 2022)
    )
    value = normalize(facts, "0000000001")[-1].values["cash_flow_growth"]
    assert value.value == 50 and value.provenance["derived"]


def test_writer_context_is_bounded_balanced_and_preserves_report_evidence():
    import copy
    import json

    from app.agents.workflow import ResearchWorkflow

    workflow = ResearchWorkflow(Settings(llm_context_chars=4000), None, None, None, None, None)
    evidence = [
        {
            "id": f"{ticker}-{i}",
            "kind": "financial",
            "ticker": ticker,
            "metric": "revenue",
            "text": "Revenue evidence " * 30,
        }
        for ticker in ["AAPL", "MSFT"]
        for i in range(20)
    ]
    evidence.insert(0, {"id": "D-risk", "kind": "filing", "text": "Supply chain risk disclosure"})
    state = {
        "question": "Compare revenue and risks",
        "plan": {"tickers": ["AAPL", "MSFT"]},
        "evidence": evidence,
        "limitations": [],
        "comparison": {"alignment_note": "Fiscal years differ"},
    }
    original = copy.deepcopy(state)
    selected = workflow.writer_payload(state)["evidence"]
    assert sum(len(json.dumps(row)) for row in selected) <= 4000
    assert selected[0]["id"] == "D-risk"
    assert {row.get("ticker") for row in selected[1:]} == {"AAPL", "MSFT"}
    assert len(selected) < len(evidence) and state == original
