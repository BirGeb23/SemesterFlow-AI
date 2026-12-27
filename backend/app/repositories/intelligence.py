from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Table, delete, update
from sqlalchemy.orm import Session

from app.db.intelligence import imports, proposals
from app.db.models import User
from app.repositories.academic import Records, Row, conflict, fingerprint, now


def save(repo: Records, t: Table, key: UUID, body: Row, **values: Any) -> Row:
    result = (
        repo.db.execute(
            t.insert()
            .values(
                user_id=repo.user.id,
                creation_key=key,
                fingerprint=fingerprint(body),
                **values,
            )
            .returning(t)
        )
        .mappings()
        .one()
    )
    return dict(result)


def change(repo: Records, t: Table, row: Row, **values: Any) -> Row:
    stmt = (
        t.update()
        .filter_by(user_id=repo.user.id, id=row["id"], revision=row["revision"])
        .values(revision=row["revision"] + 1, **values)
    )
    result = repo.db.execute(stmt.returning(t)).mappings().first()
    if not result:
        raise conflict()
    return dict(result)


def check(row: Row) -> Row:
    if row["expires_at"] <= now():
        raise HTTPException(410, "Review expired.")
    return row


def relock(repo: Records, owner: UUID, revision: int) -> None:
    user = repo.db.get(User, owner, with_for_update=True, populate_existing=True)
    if (
        not user
        or user.account_status != "active"
        or user.planning_revision != revision
    ):
        raise conflict()
    repo.user = user


def draft(
    repo: Records, key: UUID, body: Row, operation: str, payload: Row, **refs: Any
) -> Row:
    return save(
        repo,
        proposals,
        key,
        body,
        operation=operation,
        payload=payload,
        receipts={},
        planning_revision=repo.user.planning_revision,
        expires_at=now() + timedelta(hours=24),
        **refs,
    )


def purge(db: Session, clock: datetime) -> None:
    expired = proposals.c.expires_at <= clock
    db.execute(
        update(proposals)
        .where(expired, proposals.c.import_id.is_not(None))
        .values(import_id=None)
    )
    db.execute(delete(imports).where(imports.c.expires_at <= clock))
    from sqlalchemy import String, cast

    db.execute(
        delete(proposals).where(expired, cast(proposals.c.receipts, String) == "{}")
    )
    db.execute(
        update(proposals)
        .where(expired, cast(proposals.c.payload, String) != "{}")
        .values(payload={})
    )
