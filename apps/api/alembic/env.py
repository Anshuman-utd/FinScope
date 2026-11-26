import asyncio

from alembic import context
from app.core.config import get_settings
from app.db.engine import build_engine
from app.db.session import Base
from app.models import entities  # noqa: F401

config = context.config
target_metadata = Base.metadata


def run_migrations(connection):
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_object=lambda obj, name, type_, reflected, compare_to: (
            not (type_ == "index" and name == "ix_chunks_fts")
        ),
    )
    with context.begin_transaction():
        context.run_migrations()


async def online():
    engine = build_engine(get_settings().direct_database_url or get_settings().database_url)
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(online())
