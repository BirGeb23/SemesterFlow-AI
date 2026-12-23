"""The principal dependency locks the owner before any read-modify-write."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Table, select
from sqlalchemy.orm import Session

from app.db.models import User

Row = dict[str, Any]


def public(row: Row) -> Row:
    return {
        k: v
        for k, v in row.items()
        if k not in {"user_id", "creation_key", "fingerprint"}
    }


def now() -> datetime:
    return datetime.now(UTC)


def fingerprint(payload: Row) -> str:
    return sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def conflict(
    reason: str = "This record changed. Reload before saving.",
) -> HTTPException:
    return HTTPException(409, reason)


class Records:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user

    def rows(self, t: Table, **filters: Any) -> list[Row]:
        stmt = (
            select(t)
            .filter_by(user_id=self.user.id, **filters)
            .order_by(t.c.created_at, t.c.id)
        )
        return [dict(row) for row in self.db.execute(stmt).mappings()]

    def get(self, t: Table, id: UUID, active: bool = False) -> Row:
        rows = self.rows(t, id=id)
        if not rows:
            raise HTTPException(404, "Record unavailable.")
        if active and rows[0].get("archived_at"):
            raise conflict("Restore the archived record first.")
        return rows[0]

    def replay(self, t: Table, key: UUID, payload: Row) -> Row | None:
        prior = self.rows(t, creation_key=key)
        if prior and prior[0]["fingerprint"] != fingerprint(payload):
            raise conflict("This submission key was already used.")
        return prior[0] if prior else None

    def insert(self, t: Table, key: UUID, payload: Row, values: Row) -> Row:
        result = (
            self.db.execute(
                t.insert()
                .values(
                    **values,
                    user_id=self.user.id,
                    creation_key=key,
                    fingerprint=fingerprint(payload),
                )
                .returning(t)
            )
            .mappings()
            .one()
        )
        self.changed()
        return dict(result)

    def changed(self) -> None:
        # Count the entire request, including compound writes, only once.
        if not self.db.info.get("academic_change"):
            self.user.planning_revision += 1
            self.db.info["academic_change"] = True

    def update(
        self, t: Table, row: Row, revision: int, values: Row, force: bool = False
    ) -> Row:
        if row["revision"] != revision:
            raise conflict()
        if not force and all(row[k] == v for k, v in values.items()):
            return row
        result = (
            self.db.execute(
                t.update()
                .where(
                    t.c.id == row["id"],
                    t.c.user_id == self.user.id,
                    t.c.revision == revision,
                )
                .values(**values, revision=revision + 1)
                .returning(t)
            )
            .mappings()
            .one_or_none()
        )
        if result is None:
            raise conflict()
        self.changed()
        return dict(result)

    def delete(self, t: Table, row: Row, revision: int) -> None:
        if row["revision"] != revision:
            raise conflict()
        self.db.execute(
            t.delete().where(t.c.user_id == self.user.id, t.c.id == row["id"])
        )
        self.changed()

    def dependencies(self, assignment_id: UUID | None = None) -> dict[UUID, set[UUID]]:
        from app.db.academic import edges

        query = select(edges).where(edges.c.user_id == self.user.id)
        if assignment_id:
            query = query.where(edges.c.assignment_id == assignment_id)
        graph: dict[UUID, set[UUID]] = {}
        for edge in self.db.execute(query):
            graph.setdefault(edge.dependent_id, set()).add(edge.prerequisite_id)
        return graph

    def replace(self, step: Row, ids: set[UUID]) -> None:
        from app.db.academic import edges

        keys = dict(
            user_id=self.user.id,
            assignment_id=step["assignment_id"],
            dependent_id=step["id"],
        )
        self.db.execute(edges.delete().filter_by(**keys))
        if ids:
            self.db.execute(
                edges.insert(), [dict(keys, prerequisite_id=i) for i in ids]
            )
