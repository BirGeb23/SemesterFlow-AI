from alembic import context

import app.db.academic  # noqa: F401
import app.db.intelligence  # noqa: F401
import app.db.schedule  # noqa: F401
from app.core.config import Settings
from app.db.connection import connect
from app.db.models import Base


def run() -> None:
    settings = Settings()
    if settings.app_env == "production" or (settings.app_env == "test") != (
        settings.db_target != "dev"
    ):
        raise RuntimeError("Refusing to migrate a mismatched environment")
    options = dict(target_metadata=Base.metadata, compare_type=True)
    if context.is_offline_mode():
        context.configure(dialect_name="postgresql", literal_binds=True, **options)
        with context.begin_transaction():
            context.run_migrations()
        return
    # Test-only transaction on an empty private schema.
    test_db = context.config.attributes.get("test_connection")
    if test_db is not None:
        if (
            settings.app_env != "test"
            or settings.db_target != "test"
            or test_db.exec_driver_sql("SELECT current_database()").scalar_one()
            != "semesterflow_test"
            or not test_db.exec_driver_sql("SELECT current_schema()")
            .scalar_one()
            .startswith("sf_test_")
        ):
            raise RuntimeError("Unsafe test migration target")
        context.configure(connection=test_db, **options)
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = connect(settings)
    try:
        with engine.begin() as db:
            if (
                db.exec_driver_sql("SELECT current_database()").scalar_one()
                != "semesterflow_" + settings.db_target
            ):
                raise RuntimeError("Unexpected database")
            context.configure(connection=db, **options)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run()
