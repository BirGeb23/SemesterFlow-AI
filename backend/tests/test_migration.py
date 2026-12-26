"""Exercise both directions on an empty schema inside a rolled-back transaction."""

from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import insert, inspect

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
                == "0007"
            )
            # Run each transition independently on a synthetic Phase 2 account.
            from app.db.models import Preferences, User

            command.downgrade(config, "0001")
            uid = uuid4()
            conn.execute(
                insert(User).values(
                    id=uid,
                    firebase_uid=uid.hex,
                    timezone="Asia/Tokyo",
                    planning_revision=7,
                )
            )
            conn.execute(insert(Preferences).values(user_id=uid, break_minutes=17))
            for i in range(2, 8):
                for rev in (i, i - 1, i):
                    if rev == i:
                        command.upgrade(config, f"{rev:04}")
                    else:
                        command.downgrade(config, f"{rev:04}")
                    assert (
                        conn.exec_driver_sql(
                            "SELECT version_num FROM alembic_version"
                        ).scalar_one()
                        == f"{rev:04}"
                    )
                    assert conn.exec_driver_sql(
                        "SELECT timezone,planning_revision,break_minutes "
                        "FROM users JOIN student_preferences ON users.id=user_id"
                    ).one() == ("Asia/Tokyo", 7, 17)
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


def test_owner_foreign_keys_and_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import date

    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    from app.db.academic import courses, terms
    from app.db.models import User
    from app.repositories.academic import Records

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DB_TARGET", "test")
    monkeypatch.setenv("AUTH_MODE", "disabled")
    engine = connect(Settings())
    try:
        with Session(engine) as db:
            assert (
                db.connection()
                .exec_driver_sql("select current_database()")
                .scalar_one()
                == "semesterflow_test"
            )
            a, b = User(firebase_uid=uuid4().hex), User(firebase_uid=uuid4().hex)
            db.add_all([a, b])
            db.flush()
            one, two = Records(db, a), Records(db, b)
            values = dict(
                title="Test", starts_on=date(2027, 1, 1), ends_on=date(2027, 4, 1)
            )
            t = one.insert(terms, uuid4(), values, values)
            with pytest.raises(IntegrityError) as error, db.begin_nested():
                two.insert(courses, uuid4(), {}, dict(term_id=t["id"], title="Invalid"))
            assert getattr(error.value.orig, "sqlstate", None) == "23503"
            with pytest.raises(RuntimeError), db.begin_nested():
                one.insert(
                    courses, uuid4(), {}, dict(term_id=t["id"], title="Rollback")
                )
                raise RuntimeError("Injected failure")
            assert not one.rows(courses) and not two.rows(courses)
            db.rollback()
    finally:
        engine.dispose()
