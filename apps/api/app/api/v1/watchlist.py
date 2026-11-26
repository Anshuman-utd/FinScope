from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entities import Company, User, WatchlistItem
from app.schemas.contracts import CompanyOut, MessageOut
from app.services.auth import current_user

router = APIRouter(prefix="/watchlist", tags=["Watchlist"])


@router.get("", response_model=list[CompanyOut])
async def watchlist(
    user: User = Depends(current_user), db: AsyncSession = Depends(get_db, scope="function")
):
    return (
        await db.scalars(
            select(Company)
            .join(WatchlistItem)
            .where(WatchlistItem.user_id == user.id)
            .order_by(WatchlistItem.created_at.desc())
        )
    ).all()


@router.put("/{company_id}", response_model=MessageOut)
async def add(
    company_id: str,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    if not await db.get(Company, company_id):
        raise HTTPException(404, "Company not found")
    if not await db.scalar(
        select(WatchlistItem).where(
            WatchlistItem.user_id == user.id, WatchlistItem.company_id == company_id
        )
    ):
        try:
            async with db.begin_nested():
                db.add(WatchlistItem(user_id=user.id, company_id=company_id))
                await db.flush()
        except IntegrityError:
            pass  # Concurrent identical PUTs are idempotent.
    return {"message": "Company saved"}


@router.delete("/{company_id}", response_model=MessageOut)
async def remove(
    company_id: str,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    await db.execute(
        delete(WatchlistItem).where(
            WatchlistItem.user_id == user.id, WatchlistItem.company_id == company_id
        )
    )
    return {"message": "Company removed"}
