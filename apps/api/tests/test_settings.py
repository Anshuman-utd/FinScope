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
    ],
)
def test_reject_invalid_configuration(overrides):
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite+aiosqlite:///:memory:", **overrides)
