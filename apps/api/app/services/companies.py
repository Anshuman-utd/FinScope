import asyncio
import hashlib
import logging
from contextlib import asynccontextmanager
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import utcnow
from app.models.entities import CacheEntry, Company, Filing, FinancialFact, FinancialMetric
from app.schemas.contracts import FinancialPeriod, FinancialValue
from app.services.financials.normalize import normalize
from app.services.sec.client import SECClient, SECError
from app.services.sec.parsing import directory_rows, filing_rows, validate_facts

logger = logging.getLogger("finscope.sec")


class CompanyService:
    def __init__(self, settings: Settings, sec: SECClient):
        self.settings, self.sec = settings, sec
        # A fixed set of stripes bounds memory while coalescing concurrent cache misses.
        self.locks = [asyncio.Lock() for _ in range(64)]

    @asynccontextmanager
    async def lock(self, db: AsyncSession, key: str):
        number = int(hashlib.sha256(key.encode()).hexdigest()[:15], 16)
        async with self.locks[number % len(self.locks)]:
            if db.bind and db.bind.dialect.name == "postgresql":
                await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": number})
            yield

    async def cached(
        self, db: AsyncSession, key: str, url: str, hours: int, force: bool = False
    ) -> tuple[CacheEntry, bool, str | None]:
        entry = await db.get(CacheEntry, key, populate_existing=True)
        if entry and entry.expires_at > utcnow() and not force:
            return entry, False, None
        try:
            payload = await self.sec.get(url)
            if key == "directory":
                directory_rows(payload)
            elif key.startswith("filings:"):
                filing_rows(payload, key.split(":")[1])
            elif key.startswith("facts:"):
                validate_facts(payload)
        except SECError as exc:
            if entry:
                logger.warning("sec_cache_fallback", extra={"cache_key": key})
                return entry, True, "SEC refresh failed. Showing previously retrieved data."
            raise exc
        if not entry:
            entry = CacheEntry(
                key=key,
                payload=payload,
                fetched_at=utcnow(),
                expires_at=utcnow() + timedelta(hours=hours),
            )
            db.add(entry)
        else:
            entry.payload, entry.fetched_at = payload, utcnow()
            entry.expires_at = utcnow() + timedelta(hours=hours)
        await db.flush()
        return entry, False, None

    async def directory(self, db: AsyncSession, force: bool = False):
        async with self.lock(db, "directory"):
            before = await db.get(CacheEntry, "directory")
            previous_time = before.fetched_at if before else None
            entry, stale, _ = await self.cached(
                db,
                "directory",
                "https://www.sec.gov/files/company_tickers_exchange.json",
                self.settings.directory_ttl_hours,
                force,
            )
            if previous_time == entry.fetched_at:
                return entry, stale
            existing = {c.ticker: c for c in (await db.scalars(select(Company))).all()}
            for record in directory_rows(entry.payload):
                ticker = record["ticker"]
                values = {key: value for key, value in record.items() if key != "ticker"}
                if ticker in existing:
                    for key, value in values.items():
                        setattr(existing[ticker], key, value)
                else:
                    company = Company(ticker=ticker, **values)
                    db.add(company)
                    existing[ticker] = company
            await db.flush()
            return entry, stale

    async def search(self, db: AsyncSession, query: str, offset: int, limit: int):
        entry, stale = await self.directory(db)
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        condition = or_(
            Company.ticker.ilike(f"%{escaped}%", escape="\\"),
            Company.name.ilike(f"%{escaped}%", escape="\\"),
        )
        total = await db.scalar(select(func.count()).select_from(Company).where(condition))
        items = (
            await db.scalars(
                select(Company)
                .where(condition)
                .order_by((func.lower(Company.ticker) == query.lower()).desc(), Company.ticker)
                .offset(offset)
                .limit(limit)
            )
        ).all()
        return {
            "items": items,
            "total": total,
            "offset": offset,
            "limit": limit,
            "directory_updated_at": entry.fetched_at,
            "stale": stale,
        }

    async def get(self, db: AsyncSession, identifier: str) -> Company:
        company = await db.scalar(select(Company).where(Company.ticker == identifier.upper()))
        if not company:
            await self.directory(db)
            company = await db.scalar(select(Company).where(Company.ticker == identifier.upper()))
        if not company:
            raise HTTPException(404, "Company not found. Search by ticker symbol.")
        return company

    async def financials(self, db: AsyncSession, company: Company):
        async with self.lock(db, f"facts:{company.cik}"):
            cache, stale, warning = await self.cached(
                db,
                f"facts:{company.cik}",
                f"https://data.sec.gov/api/xbrl/companyfacts/CIK{company.cik}.json",
                self.settings.facts_ttl_hours,
            )
            marker_key = f"normalized:annual-v2:{company.id}"
            marker = await db.get(CacheEntry, marker_key)
            if marker is None or marker.fetched_at < cache.fetched_at:
                periods = normalize(cache.payload, company.cik)
                await db.execute(
                    delete(FinancialFact).where(FinancialFact.company_id == company.id)
                )
                await db.execute(
                    delete(FinancialMetric).where(FinancialMetric.company_id == company.id)
                )
                for period in periods:
                    for value in period.values.values():
                        model = FinancialMetric if value.provenance["derived"] else FinancialFact
                        db.add(
                            model(
                                company_id=company.id,
                                metric=value.metric,
                                value=value.value,
                                unit=value.unit,
                                period_start=value.period_start,
                                period_end=value.period_end,
                                provenance={
                                    **value.provenance,
                                    "fiscal_year": period.fiscal_year,
                                    "annual_start": period.period_start.isoformat(),
                                },
                            )
                        )
                if marker:
                    marker.fetched_at, marker.payload = cache.fetched_at, {}
                    marker.expires_at = cache.expires_at
                else:
                    db.add(
                        CacheEntry(
                            key=marker_key,
                            payload={},
                            fetched_at=cache.fetched_at,
                            expires_at=cache.expires_at,
                        )
                    )
                await db.flush()
            grouped: dict[date, FinancialPeriod] = {}
            for model in [FinancialFact, FinancialMetric]:
                for row in (
                    await db.scalars(select(model).where(model.company_id == company.id))
                ).all():
                    if row.period_end not in grouped:
                        grouped[row.period_end] = FinancialPeriod(
                            fiscal_year=row.provenance["fiscal_year"],
                            period_start=row.provenance["annual_start"],
                            period_end=row.period_end,
                            values={},
                        )
                    grouped[row.period_end].values[row.metric] = FinancialValue(
                        metric=row.metric,
                        value=row.value,
                        unit=row.unit,
                        period_start=row.period_start,
                        period_end=row.period_end,
                        provenance=row.provenance,
                    )
            return {
                "company": company,
                "periods": [grouped[d] for d in sorted(grouped)],
                "fetched_at": cache.fetched_at,
                "stale": stale,
                "warning": warning,
            }

    async def filings(self, db: AsyncSession, company: Company, offset: int, limit: int):
        async with self.lock(db, f"filings:{company.cik}"):
            cache, stale, warning = await self.cached(
                db,
                f"filings:{company.cik}",
                f"https://data.sec.gov/submissions/CIK{company.cik}.json",
                self.settings.filings_ttl_hours,
            )
            data = cache.payload
            company.industry = data.get("sicDescription") or None
            # SEC's stateOrCountryDescription can be a US state, not a country.
            # Leave country unavailable until a trustworthy country mapping exists.
            company.country = None
            existing = {
                f.accession
                for f in (
                    await db.scalars(select(Filing).where(Filing.company_id == company.id))
                ).all()
            }
            for record in filing_rows(data, company.cik):
                if record["accession"] not in existing:
                    db.add(Filing(company_id=company.id, **record))
                    existing.add(record["accession"])
            await db.flush()
            items = (
                await db.scalars(
                    select(Filing)
                    .where(Filing.company_id == company.id)
                    .order_by(Filing.filed.desc(), Filing.accession.desc())
                    .offset(offset)
                    .limit(limit)
                )
            ).all()
            return {
                "items": items,
                "fetched_at": cache.fetched_at,
                "stale": stale,
                "warning": warning,
            }
