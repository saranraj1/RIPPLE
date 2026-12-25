from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def _make_engine(database_url: str) -> Engine:
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args, future=True)

    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.close()

    return engine


engine = _make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _ensure_sqlite_columns(target_engine: Engine) -> None:
    """Idempotent lightweight migrations for existing local SQLite databases."""
    if target_engine.dialect.name != "sqlite":
        return
    with target_engine.begin() as conn:
        user_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)").fetchall()}
        if "username" not in user_cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN username VARCHAR(64)")
            conn.exec_driver_sql(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)"
            )
        if "password_hash" not in user_cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN password_hash VARCHAR(256)")

        prof_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(profiles)").fetchall()}
        if "preferred_language" not in prof_cols:
            conn.exec_driver_sql(
                "ALTER TABLE profiles ADD COLUMN preferred_language VARCHAR(16) NOT NULL DEFAULT 'ta-IN'"
            )


def _ensure_sqlite_columns(target_engine: Engine) -> None:
    """Idempotent lightweight migrations for existing local SQLite databases."""
    if target_engine.dialect.name != "sqlite":
        return
    with target_engine.begin() as conn:
        user_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)").fetchall()}
        if "username" not in user_cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN username VARCHAR(64)")
            conn.exec_driver_sql(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)"
            )
        if "password_hash" not in user_cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN password_hash VARCHAR(256)")

        prof_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(profiles)").fetchall()}
        if "preferred_language" not in prof_cols:
            conn.exec_driver_sql(
                "ALTER TABLE profiles ADD COLUMN preferred_language VARCHAR(16) NOT NULL DEFAULT 'ta-IN'"
            )


def init_db(target_engine: Engine | None = None) -> None:
    from app.db import models  # noqa: F401
    eng = target_engine or engine
    if eng.dialect.name == "sqlite":
        with eng.connect() as conn:
            conn.exec_driver_sql("PRAGMA journal_mode=WAL;")
    Base.metadata.create_all(bind=eng)
    _ensure_sqlite_columns(eng)
    _ensure_sqlite_columns(eng)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
