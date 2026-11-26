from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.db.session import get_db
from app.models.entities import AuthSession, User
from app.schemas.contracts import LoginInput, MessageOut, RegisterInput, UserOut
from app.services.auth import (
    COOKIE,
    DUMMY_HASH,
    current_user,
    digest,
    hasher,
    issue_session,
    throttle,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserOut, status_code=201)
async def register(
    body: RegisterInput,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db, scope="function"),
):
    email = str(body.email).lower()
    await throttle(request, db, email)
    if await db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(
        name=body.name,
        email=email,
        password_hash=await run_in_threadpool(hasher.hash, body.password),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "An account with this email already exists") from exc
    await issue_session(request, response, db, user)
    return user


@router.post("/login", response_model=UserOut)
async def login(
    body: LoginInput,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db, scope="function"),
):
    email = str(body.email).lower()
    await throttle(request, db, email)
    user = await db.scalar(select(User).where(User.email == email))
    valid = await verify_password(user.password_hash if user else DUMMY_HASH, body.password)
    if not valid or user is None:
        raise HTTPException(401, "Invalid email or password")
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = await run_in_threadpool(hasher.hash, body.password)
    await issue_session(request, response, db, user)
    return user


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)):
    return user


@router.post("/logout", response_model=MessageOut)
async def logout(
    request: Request, response: Response, db: AsyncSession = Depends(get_db, scope="function")
):
    await db.execute(
        delete(AuthSession).where(AuthSession.token_hash == digest(request.cookies.get(COOKIE, "")))
    )
    response.delete_cookie(
        COOKIE,
        path="/",
        secure=request.app.state.settings.secure_cookies,
        httponly=True,
        samesite="lax",
    )
    return {"message": "Signed out"}
