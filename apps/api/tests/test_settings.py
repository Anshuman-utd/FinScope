import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize(
    "overrides",
    [
        {"environment": "production"},
        {"sec_requests_per_second": 10},
        {"web_origin": "https://example.com/path"},
        {"facts_ttl_hours": 0},
        {"session_hours": 0},
        {"sec_timeout": -1},
        {"worker_heartbeat_seconds": 30, "worker_stale_seconds": 60},
        {"worker_heartbeat_seconds": 0},
        {"worker_heartbeat_seconds": 31},
        {"worker_stale_seconds": 0},
        {"worker_stale_seconds": 181},
    ],
)
def test_reject_invalid_configuration(overrides):
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite+aiosqlite:///:memory:", **overrides)


def test_worker_liveness_defaults_and_environment_overrides(monkeypatch):
    monkeypatch.delenv("WORKER_HEARTBEAT_SECONDS", raising=False)
    monkeypatch.delenv("WORKER_STALE_SECONDS", raising=False)
    settings = Settings(_env_file=None, database_url="sqlite+aiosqlite:///:memory:")
    assert (settings.worker_heartbeat_seconds, settings.worker_stale_seconds) == (12, 60)
    monkeypatch.setenv("WORKER_HEARTBEAT_SECONDS", "10")
    monkeypatch.setenv("WORKER_STALE_SECONDS", "45")
    settings = Settings(_env_file=None, database_url="sqlite+aiosqlite:///:memory:")
    assert (settings.worker_heartbeat_seconds, settings.worker_stale_seconds) == (10, 45)
