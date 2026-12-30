"""Read an owner snapshot and verify any active evidence without writing a plan."""

from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.academic import Store
from app.api.v1.availability import workspace
from app.api.v1.identity import guard
from app.api.v1.schedule import Clock
from app.db.schedule import sessions
from app.repositories import schedule as plans
from app.repositories.academic import Row, conflict, fingerprint
from app.repositories.identity import owned_preferences
from app.scheduling.calendar import minute
from app.scheduling.model import Proposal, Review, Session, Snapshot
from app.scheduling.risk import assess
from app.scheduling.snapshot import freeze
from app.schemas.identity import PreferenceView

router = APIRouter(prefix="/api/v1", dependencies=[Depends(guard)])


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    days: int = Field(default=7, ge=1, le=14)


def reviewed(repo: Store, row: Row, s: Snapshot) -> tuple[Snapshot, Proposal] | None:
    if (
        row["planning_revision"] != s.revision
        or row["engine"] != plans.ENGINE
        or row["tz_source"] != plans.TZ
        or fingerprint(row["snapshot"]) != row["input_digest"]
        or fingerprint(dict(inputs=row["input_digest"], result=row["result"]))
        != row["content_digest"]
    ):
        return None
    prior = plans.snapshots.validate_python(row["snapshot"])
    proposal = plans.proposals.validate_python(row["result"])
    blocks = tuple(
        sorted(
            Session(
                minute(b["starts_at"]),
                minute(b["ends_at"]),
                str(b["subtask_id"] or b["assignment_id"]),
                b["locked"],
            )
            for b in repo.rows(sessions, version_id=row["id"])
        )
    )
    if blocks != proposal.sessions or prior.days != s.days:
        return None
    return prior, proposal


@router.get("/risks")
def risks(repo: Store, now: Clock, scope: Annotated[Scope, Query()]) -> Row:
    return analysis(repo, now, scope)[2]


def analysis(repo: Store, now: Clock, scope: Scope) -> tuple[Row, Snapshot, Row]:
    active = plans.current(repo)
    data = workspace(repo)
    prefs = PreferenceView.model_validate(
        owned_preferences(repo.db, repo.user), from_attributes=True
    )
    try:
        s = freeze(
            data,
            prefs.model_dump(),
            now,
            scope.days,
            str(active["id"]) if active else None,
            (),
        )
    except Review as err:
        raise conflict(str(err)) from None
    exhausted = set()
    issue = None
    for a in data["assignments"]:
        for t in [a, *a["subtasks"]]:
            if t["unknown_count"] and (
                t["initial_estimate_minutes"] is not None
                or t["remaining_estimate_minutes"] is not None
            ):
                exhausted.add(str(t["id"]))
    # Scheduler inputs round protection outwards. Suppress proofs if that
    # would hide fractional capacity or change a deadline.
    due = {str(a["id"]): a["due_at"] for a in data["assignments"]}
    if any(
        due[t.assignment] and minute(due[t.assignment], True) != t.due for t in s.tasks
    ):
        issue = "partial_record"
        s = replace(
            s,
            tasks=tuple(
                replace(t, due=minute(due[t.assignment], True))
                if t.due is not None
                else t
                for t in s.tasks
            ),
        )
    if any(
        minute(e[k]) != minute(e[k], True)
        for e in data["commitments"]
        for k in ("starts_at", "ends_at")
    ):
        issue = "partial_record"
    try:
        s = replace(s, reservations=plans.held(repo, active, s))
    except Review:
        issue = "reservation_conflict"
    plan = reviewed(repo, active, s) if active else None
    return (
        data,
        s,
        assess(
            s,
            plan,
            exhausted=frozenset(exhausted),
            stale=bool(active and not plan),
            issue=issue,
        ),
    )
