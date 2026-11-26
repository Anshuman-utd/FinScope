from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResearchInput(StrictModel):
    question: str = Field(min_length=10, max_length=2000)
    tickers: list[str] = Field(default_factory=list, max_length=3)
    idempotency_key: str = Field(min_length=8, max_length=100)

    @field_validator("tickers")
    @classmethod
    def valid_tickers(cls, values):
        import re

        cleaned = list(dict.fromkeys(v.strip().upper() for v in values))
        if any(not re.fullmatch(r"[A-Z0-9][A-Z0-9.-]{0,19}", v) for v in cleaned):
            raise ValueError("Use valid ticker symbols")
        return cleaned


class Plan(StrictModel):
    tickers: list[str] = Field(max_length=3, min_length=1)
    years: int = Field(ge=1, le=5)
    fiscal_years: list[int] = Field(max_length=5)
    needs_documents: bool
    filing_form: Literal["10-K", "10-Q"]
    search_queries: list[str] = Field(max_length=3)
    tasks: list[str] = Field(min_length=1, max_length=8)
    clarification: str

    @field_validator("tickers")
    @classmethod
    def validate_tickers(cls, values):
        return ResearchInput.valid_tickers(values)


class ToolArgs(StrictModel):
    ticker: str = Field(pattern=r"^[A-Z0-9][A-Z0-9.-]{0,19}$")
    years: int = Field(default=3, ge=1, le=5)
    query: str = Field(default="", max_length=500)
    fiscal_years: list[int] = Field(default_factory=list, max_length=5)
    metrics: list[str] = Field(default_factory=list, max_length=15)


class Claim(StrictModel):
    text: str = Field(min_length=1, max_length=1500)
    evidence_ids: list[str] = Field(min_length=1, max_length=8)
    kind: Literal["interpretation", "disclosure"]


class Draft(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    findings: list[Claim] = Field(max_length=12)
    limitations: list[str] = Field(max_length=12)


class ComparisonInput(StrictModel):
    tickers: list[str] = Field(min_length=2, max_length=3)
    years: int = Field(default=3, ge=1, le=5)

    @field_validator("tickers")
    @classmethod
    def validate_tickers(cls, values):
        cleaned = ResearchInput.valid_tickers(values)
        if len(cleaned) < 2:
            raise ValueError("Select at least two different companies")
        return cleaned
