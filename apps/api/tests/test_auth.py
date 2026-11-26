from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db.session import utcnow
from app.models.entities import AuthSession, User
from tests.conftest import register


async def test_registration_persistence_and_hash(stack):
    client, sessions, _ = stack
    response = await register(client)
    assert response.status_code == 201
    assert "password" not in response.text
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "SameSite=lax" in response.headers["set-cookie"]
    assert (await client.get("/api/v1/auth/me")).json()["email"] == "researcher@example.com"
    async with sessions() as db:
        user = await db.scalar(select(User))
        assert user.password_hash.startswith("$argon2id$")
        session = await db.scalar(select(AuthSession))
        assert session.token_hash != client.cookies.get("finscope_session")
    assert (await register(client)).status_code == 409


async def test_login_logout_and_revocation(stack):
    client, _, _ = stack
    await register(client)
    old_cookie = client.cookies.get("finscope_session")
    assert (await client.post("/api/v1/auth/logout")).status_code == 200
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    client.cookies.set("finscope_session", old_cookie)
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    client.cookies.clear()
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "RESEARCHER@example.com", "password": "a secure test password"},
    )
    assert response.status_code == 200
    assert (await client.get("/api/v1/watchlist")).status_code == 200


@pytest.mark.parametrize("email", ["unknown@example.com", "researcher@example.com"])
async def test_invalid_credentials_are_generic(stack, email):
    client, _, _ = stack
    await register(client)
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": "wrong"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


async def test_expired_session_and_protected_routes(stack):
    client, sessions, _ = stack
    for path in ["/auth/me", "/watchlist", "/companies/search"]:
        assert (await client.get(f"/api/v1{path}")).status_code == 401
    await register(client)
    async with sessions() as db:
        session = await db.scalar(select(AuthSession))
        session.expires_at = utcnow() - timedelta(seconds=1)
        await db.commit()
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_csrf_validation_and_password_redaction(stack):
    client, _, _ = stack
    assert (
        await client.post("/api/v1/auth/logout", headers={"Origin": "https://evil.test"})
    ).status_code == 403
    response = await client.post(
        "/api/v1/auth/register", json={"name": "a", "email": "invalid", "password": "secret"}
    )
    assert response.status_code == 422
    assert "secret" not in response.text


async def test_auth_throttle_persists_failed_attempts(stack):
    client, _, _ = stack
    for _ in range(10):
        assert (
            await client.post(
                "/api/v1/auth/login", json={"email": "no@example.com", "password": "wrong"}
            )
        ).status_code == 401
    response = await client.post(
        "/api/v1/auth/login", json={"email": "no@example.com", "password": "wrong"}
    )
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
