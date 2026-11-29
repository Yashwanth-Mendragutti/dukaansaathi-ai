from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _configure_sqlite_connection(dbapi_connection, connection_record, is_file_backed: bool):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA busy_timeout=5000;")
    if is_file_backed:
        cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.close()


def build_engine(database_url: str | None = None):
    settings = get_settings()
    url = database_url or settings.DATABASE_URL

    if url.startswith("sqlite:///"):
        db_file_part = url.replace("sqlite:///", "", 1)
        if db_file_part and db_file_part != ":memory:":
            db_path = Path(db_file_part)
            db_path.parent.mkdir(parents=True, exist_ok=True)
        is_file_backed = db_file_part != ":memory:"
    else:
        is_file_backed = False

    engine = create_engine(
        url,
        connect_args={"check_same_thread": False} if url.startswith("sqlite") else {},
        future=True,
    )

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def on_connect(dbapi_conn, conn_rec):
            _configure_sqlite_connection(dbapi_conn, conn_rec, is_file_backed)

    return engine


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def immediate_transaction(db: Session) -> Generator[Session, None, None]:
    """
    Execute a critical financial transaction using SQLite BEGIN IMMEDIATE
    so concurrent writers serialize cleanly at the database lock level.
    """
    if db.in_transaction():
        db.commit()
    db.execute(text("BEGIN IMMEDIATE"))
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
