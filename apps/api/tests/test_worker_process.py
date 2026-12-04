"""Opt-in real worker entrypoint check; providers stay on loopback, DB stays disposable."""

import asyncio
import json
import os
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.engine import make_url

from app.models.research import WorkerHeartbeat
from tests.conftest import register
from tests.test_research import body
from tests.test_worker_availability import clear_workers


@pytest.mark.skipif(
    os.getenv("RUN_WORKER_PROCESS_TEST") != "1", reason="Opt-in subprocess heartbeat integration"
)
async def test_real_worker_renews_presence_while_idle_and_executing(stack, tmp_path):
    client, sessions, app = stack
    url = make_url(app.state.settings.database_url)
    if url.drivername != "sqlite+aiosqlite":
        pytest.skip("Run with TEST_DATABASE_URL unset to use this test's disposable SQLite file")
    assert Path(url.database).is_relative_to(tmp_path)
    await clear_workers(sessions)
    await register(client)
    assert (await client.get("/api/v1/research/availability")).json()["status"] == "unavailable"
    assert (await client.post("/api/v1/research/sessions", json=body())).status_code == 503
    requested, release = threading.Event(), threading.Event()

    class ProviderFixture(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            requested.set()
            # Hold an actual SDK call across a heartbeat interval while the job is running.
            release.wait(60)
            plan = {
                "tickers": ["TEST"],
                "years": 3,
                "fiscal_years": [],
                "needs_documents": False,
                "filing_form": "10-K",
                "search_queries": [],
                "tasks": ["Fixture heartbeat check"],
                "clarification": "Fixture stops here without contacting external providers.",
            }
            payload = json.dumps(
                {
                    "id": "fixture",
                    "object": "chat.completion",
                    "created": 0,
                    "model": "test-model",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": json.dumps(plan)},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), ProviderFixture)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    env = {
        **os.environ,
        "DATABASE_URL": app.state.settings.database_url,
        "DIRECT_DATABASE_URL": app.state.settings.database_url,
        "ENVIRONMENT": "test",
        "WEB_ORIGIN": "http://localhost:3000",
        "SECURE_COOKIES": "false",
        "GROQ_API_KEY": "fixture-only",
        "GROQ_BASE_URL": f"http://127.0.0.1:{server.server_port}",
        "WORKER_HEARTBEAT_SECONDS": "12",
        "WORKER_STALE_SECONDS": "60",
        "LLM_TIMEOUT": "60",
        "NO_PROXY": "127.0.0.1,localhost",
    }
    worker = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.workers.research",
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    async def fresh_after(previous=None):
        async with asyncio.timeout(35):
            while True:
                assert worker.returncode is None, "Worker exited before renewing presence"
                async with sessions() as db:
                    seen = await db.scalar(select(WorkerHeartbeat.last_seen))
                if seen is not None and (previous is None or seen > previous):
                    return seen
                await asyncio.sleep(0.2)

    try:
        first = await fresh_after()
        assert (await client.get("/api/v1/research/availability")).json()["status"] == "available"
        await fresh_after(first)
        created = await client.post("/api/v1/research/sessions", json=body())
        assert created.status_code == 201
        jid = created.json()["job"]["id"]
        assert await asyncio.to_thread(requested.wait, 15), "Worker never reached the SDK fixture"
        assert (await client.get(f"/api/v1/research/jobs/{jid}")).json()["status"] == "running"
        async with sessions() as db:
            busy = await db.scalar(select(WorkerHeartbeat.last_seen))
        await fresh_after(busy)
        assert (await client.get(f"/api/v1/research/jobs/{jid}")).json()["status"] == "running"
        assert (await client.get("/api/v1/research/availability")).json()["status"] == "available"
        release.set()
        async with asyncio.timeout(10):
            while True:
                job = (await client.get(f"/api/v1/research/jobs/{jid}")).json()
                if job["status"] == "failed":
                    assert "Clarification needed: Fixture stops here" in job["error"]
                    break
                await asyncio.sleep(0.2)
    finally:
        release.set()
        if worker.returncode is None:
            worker.send_signal(signal.SIGINT)
        try:
            _, stderr = await asyncio.wait_for(worker.communicate(), 10)
        except TimeoutError:
            worker.kill()
            await worker.communicate()
            raise
        await asyncio.to_thread(server.shutdown)
        server.server_close()
        thread.join(timeout=2)
    assert worker.returncode == 0 and b"AttributeError" not in stderr
    assert (await client.get("/api/v1/research/availability")).json()["status"] == "unavailable"
