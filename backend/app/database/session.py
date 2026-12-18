from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

_settings = get_settings()

connect_args: dict[str, Any] = {}
engine_kwargs: dict[str, Any] = {
    "pool_pre_ping": True,
    "future": True,
}

if _settings.database_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False
elif _settings.is_supabase_pooler:
    # Disable psycopg3 prepared statements when connecting through Supabase PgBouncer (port 6543)
    connect_args["prepare_threshold"] = None
    engine_kwargs["poolclass"] = NullPool
else:
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 10

engine = create_engine(
    _settings.database_url,
    connect_args=connect_args,
    **engine_kwargs,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
