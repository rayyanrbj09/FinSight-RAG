from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import URL

from core.config import settings
from db.database import verify_database_schema


ROOT = Path(__file__).resolve().parents[1]
INITIAL_REVISION = "20261128_initial"


def test_fresh_migration_chain_and_startup_schema_check(tmp_path, monkeypatch):
    database_path = tmp_path / "migration-test.sqlite"
    database_url = URL.create(
        "sqlite",
        database=database_path.as_posix(),
    ).render_as_string(hide_password=False)
    monkeypatch.setattr(settings, "DATABASE_URL", database_url)
    engine = create_engine(database_url)
    config = Config(str(ROOT / "alembic.ini"))

    try:
        command.upgrade(config, INITIAL_REVISION)
        inspector = inspect(engine)
        assert {
            "users",
            "companies",
            "transcripts",
            "chunks",
            "sentiments",
            "vector_indices",
        }.issubset(inspector.get_table_names())
        assert "owner_user_id" not in {
            column["name"] for column in inspector.get_columns("transcripts")
        }
        assert any(
            index["name"] == "ix_vector_indices_company_id" and index["unique"]
            for index in inspector.get_indexes("vector_indices")
        )
        with pytest.raises(RuntimeError, match="not at head"):
            verify_database_schema(engine)

        command.upgrade(config, "head")
        inspector = inspect(engine)
        assert frozenset({
            "owner_user_id",
            "company_id",
            "quarter",
            "year",
        }) in {
            frozenset(constraint["column_names"])
            for constraint in inspector.get_unique_constraints("transcripts")
        }
        assert frozenset({
            "owner_user_id",
            "company_id",
        }) in {
            frozenset(constraint["column_names"])
            for constraint in inspector.get_unique_constraints("vector_indices")
        }
        assert any(
            index["name"] == "ix_vector_indices_company_id"
            and not index["unique"]
            for index in inspector.get_indexes("vector_indices")
        )
        assert any(
            foreign_key["constrained_columns"] == ["owner_user_id"]
            and foreign_key["referred_table"] == "users"
            for foreign_key in inspector.get_foreign_keys("transcripts")
        )
        verify_database_schema(engine)

        command.downgrade(config, INITIAL_REVISION)
        inspector = inspect(engine)
        assert "owner_user_id" not in {
            column["name"] for column in inspector.get_columns("transcripts")
        }
        assert any(
            index["name"] == "ix_vector_indices_company_id" and index["unique"]
            for index in inspector.get_indexes("vector_indices")
        )

        command.upgrade(config, "head")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, email, username, full_name, hashed_password) "
                    "VALUES (1, 'one@example.test', 'one', 'User One', 'hash'), "
                    "(2, 'two@example.test', 'two', 'User Two', 'hash')"
                )
            )
            connection.execute(
                text("INSERT INTO companies (id, name) VALUES (1, 'Acme')")
            )
            connection.execute(
                text(
                    "INSERT INTO transcripts "
                    "(id, owner_user_id, company_id, company_name, quarter, year) "
                    "VALUES (1, 1, 1, 'Acme', 'Q1', 2025), "
                    "(2, 2, 1, 'Acme', 'Q1', 2025)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO vector_indices "
                    "(id, owner_user_id, company_id, index_path, embedding_model) "
                    "VALUES (1, 1, 1, 'one.index', 'test'), "
                    "(2, 2, 1, 'two.index', 'test')"
                )
            )

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO transcripts "
                        "(owner_user_id, company_id, company_name, quarter, year) "
                        "VALUES (1, 1, 'Acme', 'Q1', 2025)"
                    )
                )
        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO vector_indices "
                        "(owner_user_id, company_id, index_path, embedding_model) "
                        "VALUES (1, 1, 'duplicate.index', 'test')"
                    )
                )
        with pytest.raises(RuntimeError, match="user-owned rows"):
            command.downgrade(config, INITIAL_REVISION)
    finally:
        engine.dispose()


def test_startup_rejects_revision_marker_without_application_schema(tmp_path):
    database_path = tmp_path / "marked-empty.sqlite"
    database_url = URL.create(
        "sqlite",
        database=database_path.as_posix(),
    ).render_as_string(hide_password=False)
    engine = create_engine(database_url)

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"
            )
            connection.exec_driver_sql(
                "INSERT INTO alembic_version (version_num) VALUES (?)",
                ("20261126_owner_scope",),
            )

        with pytest.raises(RuntimeError, match="missing application tables"):
            verify_database_schema(engine)
    finally:
        engine.dispose()
