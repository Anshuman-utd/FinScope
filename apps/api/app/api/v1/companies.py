from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.contracts import CompanyOut, CompanySearch, FilingsOut, FinancialsOut
from app.services.auth import current_user

Ticker = Annotated[str, Path(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9][A-Za-z0-9.-]*$")]

router = APIRouter(prefix="/companies", tags=["Companies"], dependencies=[Depends(current_user)])


@router.get("/search", response_model=CompanySearch)
async def search(
    request: Request,
    q: str = Query("", max_length=100),
    offset: int = Query(0, ge=0, le=100000),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    return await request.app.state.companies.search(db, q.strip(), offset, limit)


@router.get("/{ticker}", response_model=CompanyOut)
async def company(
    ticker: Ticker, request: Request, db: AsyncSession = Depends(get_db, scope="function")
):
    return await request.app.state.companies.get(db, ticker)


@router.get("/{ticker}/financials", response_model=FinancialsOut)
async def financials(
    ticker: Ticker, request: Request, db: AsyncSession = Depends(get_db, scope="function")
):
    service = request.app.state.companies
    return await service.financials(db, await service.get(db, ticker))


@router.get("/{ticker}/filings", response_model=FilingsOut)
async def filings(
    ticker: Ticker,
    request: Request,
    offset: int = Query(0, ge=0, le=100000),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    service = request.app.state.companies
    return await service.filings(db, await service.get(db, ticker), offset, limit)
