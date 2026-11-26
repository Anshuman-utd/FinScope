"""TLS-verified PostgreSQL URL adaptation without logging credentials."""

import ssl
from uuid import uuid4

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool


def build_engine(url: str, **options):
    parsed = make_url(url)
    if parsed.drivername == "sqlite+aiosqlite":
        return create_async_engine(url, **options)
    if parsed.drivername in {"postgres", "postgresql"}:
        parsed = parsed.set(drivername="postgresql+asyncpg")
    query = dict(parsed.query)
    mode = query.pop("sslmode", None) or query.pop("ssl", None)
    connect_args = {"timeout": 20, "command_timeout": 60}
    local = parsed.host in {"localhost", "127.0.0.1", "::1"}
    if mode in {"disable", "false"} and not local:
        raise ValueError("Hosted database connections require certificate-verified TLS")
    if not local or mode in {"require", "verify-ca", "verify-full", "true"}:
        connect_args["ssl"] = ssl.create_default_context()
    for key in ("pgbouncer", "connection_limit", "pool_timeout"):
        query.pop(key, None)
    # Transaction poolers cannot rely on session-scoped prepared-statement names.
    connect_args["statement_cache_size"] = 0
    connect_args["prepared_statement_name_func"] = lambda: f"__finscope_{uuid4().hex}__"
    query["prepared_statement_cache_size"] = "0"
    return create_async_engine(
        parsed.set(query=query), poolclass=NullPool, connect_args=connect_args, **options
    )
