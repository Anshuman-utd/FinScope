import hashlib
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.db.session import get_db, utcnow
from app.models.entities import AuthSession, AuthThrottle, User

COOKIE = "finscope_session"
hasher = PasswordHasher()
# Equal-cost password verification for unknown accounts.
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


async def throttle(request: Request, db: AsyncSession, email: str) -> None:
    now = utcnow()
    await db.execute(delete(AuthThrottle).where(AuthThrottle.expires_at < now))
    # IP is the direct peer. Do not trust arbitrary client-supplied X-Forwarded-For.
    peer = request.client.host if request.client else "unknown"
    for raw, limit in [(f"ip:{peer}", 30), (f"email:{email}", 10)]:
        key = digest(raw)
        # Serialize updates across workers, including insertion races, on PostgreSQL.
        if db.bind and db.bind.dialect.name == "postgresql":
            from sqlalchemy import text

            await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": int(key[:15], 16)})
        bucket = await db.get(AuthThrottle, key)
        if bucket and bucket.attempts >= limit:
            await db.commit()
            raise HTTPException(
                429, "Too many attempts. Try again in a minute.", headers={"Retry-After": "60"}
            )
        if bucket:
            await db.execute(
                update(AuthThrottle)
                .where(AuthThrottle.key == key)
                .values(attempts=AuthThrottle.attempts + 1)
            )
        else:
            db.add(AuthThrottle(key=key, attempts=1, expires_at=now + timedelta(minutes=1)))
    # Persist failed attempts too; the route's transaction starts again after this commit.
    await db.commit()


async def verify_password(encoded: str, password: str) -> bool:
    try:
        return await run_in_threadpool(hasher.verify, encoded, password)
    except (VerificationError, InvalidHashError):
        return False


async def issue_session(request: Request, response: Response, db: AsyncSession, user: User):
    settings = request.app.state.settings
    old = request.cookies.get(COOKIE)
    if old:
        await db.execute(delete(AuthSession).where(AuthSession.token_hash == digest(old)))
    await db.execute(delete(AuthSession).where(AuthSession.expires_at < utcnow()))
    token = secrets.token_urlsafe(48)
    db.add(
        AuthSession(
            token_hash=digest(token),
            user_id=user.id,
            expires_at=utcnow() + timedelta(hours=settings.session_hours),
        )
    )
    response.set_cookie(
        COOKIE,
        token,
        max_age=settings.session_hours * 3600,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/",
    )


async def current_user(
    request: Request, db: AsyncSession = Depends(get_db, scope="function")
) -> User:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Sign in to continue")
    user = await db.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(AuthSession.token_hash == digest(token), AuthSession.expires_at > utcnow())
    )
    if user is None:
        raise HTTPException(401, "Your session has expired. Sign in again.")
    return user
