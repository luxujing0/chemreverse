from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings


def _normalize_database_url(raw_url: str) -> str:
    url = raw_url.strip()
    # Normalize standard postgres:// or postgresql:// URLs to SQLAlchemy psycopg3 driver
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url and "+psycopg2" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


NORMALIZED_DATABASE_URL = _normalize_database_url(settings.DATABASE_URL)
IS_SQLITE = NORMALIZED_DATABASE_URL.startswith("sqlite")
IS_DATABASE_PERSISTENT = not IS_SQLITE

connect_args = {"check_same_thread": False} if IS_SQLITE else {}
engine_kwargs = {"connect_args": connect_args, "future": True}
if not IS_SQLITE:
    engine_kwargs["pool_pre_ping"] = True

engine = create_engine(NORMALIZED_DATABASE_URL, **engine_kwargs)

if not IS_SQLITE:
    @event.listens_for(engine, "connect")
    def _set_pg_utc(dbapi_conn, _connection_record):
        # A rollback of the first request would also undo a transactional SET.
        previous_autocommit = dbapi_conn.autocommit
        try:
            dbapi_conn.autocommit = True
            with dbapi_conn.cursor() as cur:
                cur.execute("SET TIME ZONE 'UTC'")
        finally:
            dbapi_conn.autocommit = previous_autocommit

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
