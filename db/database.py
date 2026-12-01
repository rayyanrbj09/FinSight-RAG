import logging
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from core.config import settings

logger = logging.getLogger(__name__)


def get_database_url() -> str:
    """Get database URL from settings."""
    return settings.DATABASE_URL


engine = create_engine(
    get_database_url(),
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def verify_database_schema(database_engine: Engine = engine) -> None:
    """Require the database schema to be present and at the current Alembic head."""
    config_path = Path(__file__).resolve().parent.parent / "alembic.ini"
    script = ScriptDirectory.from_config(Config(str(config_path)))
    expected_heads = set(script.get_heads())
    if not expected_heads:
        raise RuntimeError("No Alembic migration heads are configured")

    with database_engine.connect() as connection:
        current_heads = set(MigrationContext.configure(connection).get_current_heads())
        missing_tables = {
            "users",
            "companies",
            "transcripts",
            "chunks",
            "sentiments",
            "vector_indices",
        } - set(inspect(connection).get_table_names())

    if missing_tables:
        missing = ", ".join(sorted(missing_tables))
        raise RuntimeError(
            f"Database is missing application tables: {missing}. "
            "Run `python -m alembic upgrade head` before starting the application."
        )
    if current_heads != expected_heads:
        current = ", ".join(sorted(current_heads)) or "none"
        expected = ", ".join(sorted(expected_heads))
        raise RuntimeError(
            f"Database migrations are not at head (current: {current}; expected: {expected}). "
            "Run `python -m alembic upgrade head` before starting the application."
        )


def get_db():
    """Dependency for getting database session."""
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error(f"Database session error: {e}")
        db.rollback()
        raise
    finally:
        db.close()

if "sqlite" in get_database_url():

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()