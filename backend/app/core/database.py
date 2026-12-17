from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings

_LOCAL_HOSTS = {None, "", "localhost", "127.0.0.1", "::1"}


def build_engine(database_url: str):
    url = make_url(database_url)
    kwargs: dict = {"pool_pre_ping": True}
    connect_args: dict = {}

    # Supabase only accepts encrypted connections. Ask for it unless the URL says otherwise
    # (a local Postgres used for development has no SSL).
    if url.host not in _LOCAL_HOSTS and "sslmode" not in url.query:
        connect_args["sslmode"] = "require"

    if url.port == 6543:
        # Supabase's transaction pooler (port 6543) is already a pool. Keeping our own
        # open connections behind it only wastes slots, so open and close per use.
        kwargs["poolclass"] = NullPool
    else:
        # Small pool: Supabase plans have a limited number of database connections.
        kwargs.update(pool_size=5, max_overflow=5, pool_recycle=1800)

    return create_engine(url, connect_args=connect_args, **kwargs)


engine = build_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a DB session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
