"""Exercise both directions on an empty schema inside a rolled-back transaction."""

from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.core.config import Settings
from app.db.connection import connect
from app.db.models import Base


def test_postgres_migration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DB_TARGET", "test")
    monkeypatch.setenv("AUTH_MODE", "disabled")
    engine = connect(Settings())
    schema = "sf_test_" + uuid4().hex
    config = Config("alembic.ini")
    try:
        with engine.connect() as conn:
            assert (
                conn.exec_driver_sql("SELECT current_database()").scalar_one()
                == "semesterflow_test"
            )
            conn.exec_driver_sql(f"CREATE SCHEMA {schema}")
            conn.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
            config.attributes["test_connection"] = conn
            command.upgrade(config, "head")
            for name, table in Base.metadata.tables.items():
                columns = inspect(conn).get_columns(name, schema=schema)
                assert {c["name"] for c in columns} == set(table.columns.keys())
            command.downgrade(config, "base")
            assert set(inspect(conn).get_table_names(schema=schema)) == {
                "alembic_version"
            }
            conn.rollback()
            assert not inspect(conn).has_schema(schema)
    finally:
        engine.dispose()
