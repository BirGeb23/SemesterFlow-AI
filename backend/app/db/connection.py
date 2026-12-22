from pathlib import Path

from sqlalchemy import URL, Engine, create_engine

from app.core.config import Settings


def connect(settings: Settings) -> Engine:
    # No arbitrary DSN or network fallback, even when libpq has global defaults.
    directory = Path(__file__).resolve().parents[3] / ".tools" / "pgdata"
    url = URL.create(
        "postgresql+psycopg",
        database="semesterflow_" + settings.db_target,
        query={"host": str(directory), "port": "55432", "connect_timeout": "3"},
    )
    return create_engine(
        url,
        connect_args={"options": "-c timezone=UTC"},
        pool_size=5,
        max_overflow=2,
        pool_pre_ping=True,
        pool_timeout=5,
        hide_parameters=True,
    )
