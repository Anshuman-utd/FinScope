import re
from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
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

    @field_validator("database_url")
    @classmethod
    def database_driver(cls, value: str) -> str:
        if not value.startswith(("postgresql+asyncpg://", "sqlite+aiosqlite://")):
            raise ValueError("Use postgresql+asyncpg:// (SQLite is supported only for tests)")
        return value

    @model_validator(mode="after")
    def validate_settings(self):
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
