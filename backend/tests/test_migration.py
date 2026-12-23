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
            command.upgrade(config, "head")
            assert set(inspect(conn).get_table_names(schema=schema)) == {
                "alembic_version",
                *Base.metadata.tables,
            }
            assert (
                conn.exec_driver_sql(
                    "SELECT version_num FROM alembic_version"
                ).scalar_one()
                == "0003"
            )
            conn.rollback()
            assert not inspect(conn).has_schema(schema)
    finally:
        engine.dispose()


def test_postgres_identity_constraints(monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    from app.db.models import Preferences, User

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DB_TARGET", "test")
    monkeypatch.setenv("AUTH_MODE", "disabled")
    engine = connect(Settings())
    try:
        with Session(engine) as db:
            assert (
                db.connection()
                .exec_driver_sql("SELECT current_database()")
                .scalar_one()
                == "semesterflow_test"
            )
            owner = User(firebase_uid=uuid4().hex)
            db.add(owner)
            db.flush()
            db.add(Preferences(user_id=owner.id))
            db.flush()
            for invalid, code in [
                (User(firebase_uid=owner.firebase_uid), "23505"),
                (Preferences(user_id=owner.id), "23505"),
                (Preferences(user_id=uuid4()), "23503"),
                (User(firebase_uid=uuid4().hex, planning_revision=-1), "23514"),
            ]:
                with pytest.raises(IntegrityError) as failure, db.begin_nested():
                    db.add(invalid)
                    db.flush()
                assert getattr(failure.value.orig, "sqlstate", None) == code
            assert db.get_one(Preferences, owner.id).break_minutes == 10
            db.rollback()
    finally:
        engine.dispose()
