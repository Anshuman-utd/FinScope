from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Name cannot be blank")
        return value.strip()


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    email: str
    created_at: datetime


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    cik: str
    ticker: str
    name: str
    exchange: str | None
    country: str | None
    industry: str | None
    provider: str


class CompanySearch(BaseModel):
    items: list[CompanyOut]
    total: int
    offset: int
    limit: int
    directory_updated_at: datetime | None
    stale: bool


class FinancialValue(BaseModel):
    metric: str
    value: Decimal
    unit: str
    period_start: date | None
    period_end: date
    provenance: dict[str, Any]


class FinancialPeriod(BaseModel):
    fiscal_year: int
    period_start: date
    period_end: date
    values: dict[str, FinancialValue]


class FinancialsOut(BaseModel):
    company: CompanyOut
    periods: list[FinancialPeriod]
    fetched_at: datetime
    stale: bool
    warning: str | None = None


class FilingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    form: str
    accession: str
    filed: date
    period_end: date | None
    url: str | None


class FilingsOut(BaseModel):
    items: list[FilingOut]
    fetched_at: datetime
    stale: bool
    warning: str | None = None


class HealthOut(BaseModel):
    status: str
    database: str


class MessageOut(BaseModel):
    message: str
