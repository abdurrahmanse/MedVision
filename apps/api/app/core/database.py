from collections.abc import AsyncIterator

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

settings = get_settings()


def _normalize_url(raw_url: str) -> URL:
    """Force the asyncpg driver and translate libpq-only query parameters."""
    if raw_url.startswith("postgres://"):
        raw_url = raw_url.replace("postgres://", "postgresql://", 1)
    url = make_url(raw_url)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+asyncpg")
    if url.drivername == "postgresql+asyncpg":
        # asyncpg rejects "sslmode" and "channel_binding", which Neon puts in its connection strings
        sslmode = url.query.get("sslmode")
        url = url.difference_update_query(["sslmode", "channel_binding"])
        if sslmode:
            url = url.update_query_dict({"ssl": sslmode})
    return url


_url = _normalize_url(settings.database_url)
DATABASE_URL = _url.render_as_string(hide_password=False)

engine_options: dict = {"echo": settings.sql_echo}
if _url.drivername == "postgresql+asyncpg":
    engine_options.update(
        # Serverless Postgres suspends after 5 idle minutes. Replacing connections before that age
        # avoids dead ones without "pool_pre_ping", which costs extra round trips on every request.
        pool_recycle=240,
        # Fail with a clear error instead of hanging; allows for a suspended database waking up
        connect_args={"timeout": 15},
    )

engine = create_async_engine(_url, **engine_options)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def use_autocommit(session: AsyncSession) -> None:
    """For single-statement reads: skip BEGIN/COMMIT, each of which is a network round trip."""
    await session.connection(execution_options={"isolation_level": "AUTOCOMMIT"})


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
