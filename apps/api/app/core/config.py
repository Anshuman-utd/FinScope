import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            Path(__file__).resolve().parents[4] / "apps/api/.env",
            Path(__file__).resolve().parents[4] / ".env",
        ),
        extra="ignore",
        hide_input_in_errors=True,
    )
    database_url: str = Field(repr=False)
    direct_database_url: str | None = Field(default=None, repr=False)
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-120b"
    llm_max_calls: int = Field(default=6, ge=2, le=12)
    llm_token_budget: int = Field(default=24000, ge=2000, le=100000)
    llm_context_chars: int = Field(default=12000, ge=4000, le=30000)
    llm_timeout: float = Field(default=60, ge=5, le=120)
    research_timeout: int = Field(default=600, ge=60, le=1800)
    tool_max_calls: int = Field(default=18, ge=3, le=30)
    max_documents: int = Field(default=3, ge=1, le=6)
    max_chunks: int = Field(default=10, ge=1, le=20)
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimensions: int = Field(default=384, ge=1, le=4096)
    vector_enabled: bool = True
    document_max_bytes: int = 15000000
    worker_lease_seconds: int = Field(default=90, ge=30, le=600)
    worker_max_attempts: int = Field(default=2, ge=1, le=3)
    worker_heartbeat_seconds: int = Field(default=12, ge=5, le=30)
    worker_stale_seconds: int = Field(default=60, ge=30, le=180)
    max_jobs_per_user: int = Field(default=2, ge=1, le=5)
    web_origin: str = "http://localhost:3000"
    environment: str = "development"
    secure_cookies: bool = False
    session_hours: int = 168
    sec_user_agent: str = ""
    sec_timeout: float = Field(default=30, gt=0, le=120)
    sec_requests_per_second: float = 3
    directory_ttl_hours: int = Field(default=168, gt=0)
    facts_ttl_hours: int = Field(default=24, gt=0)
    filings_ttl_hours: int = Field(default=6, gt=0)

    @field_validator("database_url", "direct_database_url")
    @classmethod
    def database_driver(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value.startswith(("postgres://", "postgresql://")):
            value = "postgresql+asyncpg://" + value.split("://", 1)[1]
        if not value.startswith(("postgresql+asyncpg://", "sqlite+aiosqlite://")):
            raise ValueError("Use postgresql+asyncpg:// (SQLite is supported only for tests)")
        return value

    @model_validator(mode="after")
    def validate_settings(self):
        if self.worker_stale_seconds < self.worker_heartbeat_seconds * 3:
            raise ValueError("Worker stale threshold must cover at least three heartbeat intervals")
        origin = urlsplit(self.web_origin)
        if (
            origin.scheme not in {"http", "https"}
            or not origin.hostname
            or origin.path
            or origin.query
            or origin.fragment
            or origin.username
        ):
            raise ValueError(
                "WEB_ORIGIN must be an HTTP(S) origin without a path or trailing slash"
            )
        if not 0 < self.sec_requests_per_second <= 5:
            raise ValueError("SEC request rate must be between 0 and 5")
        if self.session_hours < 1 or self.session_hours > 720:
            raise ValueError("Session lifetime must be between 1 and 720 hours")
        if self.environment not in {"development", "test", "production"}:
            raise ValueError("Unknown environment")
        if self.environment == "production":
            if not self.secure_cookies or not self.web_origin.startswith("https://"):
                raise ValueError("Production requires secure cookies and an HTTPS web origin")
            if not self.database_url.startswith("postgresql+asyncpg://"):
                raise ValueError("Production requires PostgreSQL")
        return self

    def require_sec_contact(self) -> str:
        match = re.search(r"[\w.+-]+@([\w.-]+\.[A-Za-z]{2,})", self.sec_user_agent)
        if not match or match.group(1).lower() in {"example.com", "example.org", "example.net"}:
            raise ValueError(
                "Configure SEC_USER_AGENT with project identification and real contact email"
            )
        return self.sec_user_agent


@lru_cache
def get_settings() -> Settings:
    return Settings()
