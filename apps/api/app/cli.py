"""Explicit operator-only refresh; never an unauthenticated public write endpoint."""

import asyncio

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.services.companies import CompanyService
from app.services.sec.client import SECClient


async def refresh():
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    try:
        async with httpx.AsyncClient(timeout=settings.sec_timeout) as http:
            service = CompanyService(settings, SECClient(settings, http))
            async with async_sessionmaker(engine, expire_on_commit=False)() as db:
                entry, stale = await service.directory(db, force=True)
                await db.commit()
                print(f"Directory retrieved: {entry.fetched_at} UTC; stale={stale}")
                if stale:
                    raise SystemExit(1)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(refresh())
