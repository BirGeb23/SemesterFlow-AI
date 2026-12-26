from dataclasses import replace
from datetime import UTC, datetime
from threading import BoundedSemaphore
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StrictBool, StrictInt

from app.api.v1.academic import Key, Store
from app.api.v1.availability import workspace
from app.api.v1.identity import guard
from app.db.schedule import sessions, versions
from app.repositories import schedule as plans
from app.repositories.academic import Row, conflict, fingerprint, public
from app.repositories.identity import owned_preferences
from app.scheduling.calendar import minute
from app.scheduling.engine import generate
from app.scheduling.model import Review, Snapshot
from app.scheduling.snapshot import freeze
from app.scheduling.validator import validate
from app.schemas.academic import Form, Revision
from app.schemas.identity import PreferenceView

router = APIRouter(prefix="/api/v1", dependencies=[Depends(guard)])
capacity = BoundedSemaphore(2)


def clock() -> datetime:
    return datetime.now(UTC)


Clock = Annotated[datetime, Depends(clock)]


class Horizon(Form):
    days: StrictInt = Field(default=7, ge=1, le=14)


class Decision(Form):
    digest: str = Field(min_length=64, max_length=64)
    acknowledge_partial: StrictBool = False


class Lock(Form):
    revision: Revision
    locked: StrictBool


def capture(repo: Store, days: int, now: datetime) -> Snapshot:
    base = plans.current(repo)
    prefs = PreferenceView.model_validate(
        owned_preferences(repo.db, repo.user), from_attributes=True
    )
    snap = freeze(
        workspace(repo),
        prefs.model_dump(),
        now,
        days,
        str(base["id"]) if base else None,
        (),
    )
    return replace(snap, reservations=plans.held(repo, base, snap))


def view(repo: Store, row: Row, now: datetime) -> Row:
    s = plans.snapshots.validate_python(row["snapshot"])
    active = plans.current(repo)
    base = active["id"] if active else None
    draft = row["state"] == "draft"
    stale = (
        row["planning_revision"] != repo.user.planning_revision
        or (draft and row["base_id"] != base)
        or row["engine"] != plans.ENGINE
        or row["tz_source"] != plans.TZ
    )
    blocks = repo.rows(sessions, version_id=row["id"])
    blocks.sort(key=lambda r: r["starts_at"])
    return dict(
        id=row["id"],
        state=row["state"],
        event_id=row["event_id"],
        stale=stale,
        expired=draft and row["expires_at"] <= now,
        expires_at=row["expires_at"],
        server_time=now,
        digest=row["content_digest"],
        days=s.days,
        zone=s.zone,
        tasks=s.tasks,
        result=row["result"],
        sessions=[public(r) for r in blocks],
    )


@router.get("/schedules/current")
def active(repo: Store, now: Clock) -> Row | None:
    row = plans.current(repo)
    return view(repo, row, now) if row else None


@router.get("/schedules/{id}")
def detail(repo: Store, id: UUID, now: Clock) -> Row:
    return view(repo, repo.get(versions, id), now)


@router.post("/schedules/generate", status_code=201)
def preview(repo: Store, key: Key, data: Horizon, now: Clock) -> Row:
    body = data.model_dump()
    prior = repo.replay(versions, key, body)
    if prior:
        return view(repo, prior, now)
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, "Scheduling busy. Retry shortly.")
    try:
        s = capture(repo, data.days, now)
        repo.db.commit()
        result = generate(s)
        plans.relock(repo, s)
        prior = repo.replay(versions, key, body)
        return view(repo, prior or plans.store(repo, s, result, key, body), now)
    except Review as err:
        raise conflict(str(err)) from None
    finally:
        capacity.release()


def decision(
    repo: Store, id: UUID, key: UUID, data: Decision, now: datetime, action: str
) -> Row:
    row = repo.get(versions, id)
    if row["event_id"]:
        raise conflict("Decide grouped options through recovery.")
    identity = fingerprint(dict(data.model_dump(), action=action, id=id))
    if repo.rows(versions, decision_key=key):
        if row["decision_key"] == key and row["decision_hash"] == identity:
            return dict(id=id, decision=action)
        raise conflict("Decision key reused.")
    if row["state"] != "draft" or row["content_digest"] != data.digest:
        raise conflict("Review the exact current draft.")
    if action == "active":
        info = view(repo, row, now)
        result = plans.proposals.validate_python(row["result"])
        if (
            info["stale"]
            or info["expired"]
            or result.state not in {"partial", "complete"}
        ):
            raise conflict("Expired, stale or empty preview. Regenerate.")
        if result.state == "partial" and not data.acknowledge_partial:
            raise conflict("Acknowledge outstanding work.")
        try:
            s = plans.snapshots.validate_python(row["snapshot"])
            fresh = capture(repo, s.days, now)
            if fresh.reservations != s.reservations or (
                any(r.start <= minute(s.clock) < r.end for r in s.reservations)
                and minute(now) != minute(s.clock)
            ):
                raise conflict("Current reservations changed. Regenerate.")
            if (
                replace(fresh, clock=s.clock) != s
                or fingerprint(row["snapshot"]) != row["input_digest"]
                or fingerprint(dict(inputs=row["input_digest"], result=row["result"]))
                != data.digest
            ):
                raise conflict("Inputs changed. Regenerate.")
            actual = [
                (
                    str(b["subtask_id"] or b["assignment_id"]),
                    minute(b["starts_at"]),
                    minute(b["ends_at"]),
                    b["locked"],
                )
                for b in info["sessions"]
            ]
            if actual != [(r.task, r.start, r.end, r.fixed) for r in result.sessions]:
                raise conflict("Allocation changed. Regenerate.")
            validate(s, result)
        except Review as err:
            raise conflict(str(err)) from None
    plans.decide(repo, row, action, key, identity, now)
    return dict(id=id, decision=action)


@router.post("/schedules/{id}/activate")
def activate(repo: Store, id: UUID, key: Key, data: Decision, now: Clock) -> Row:
    return decision(repo, id, key, data, now, "active")


@router.post("/schedules/{id}/reject")
def reject(repo: Store, id: UUID, key: Key, data: Decision, now: Clock) -> Row:
    return decision(repo, id, key, data, now, "rejected")


@router.patch("/study-sessions/{id}")
def lock(repo: Store, id: UUID, data: Lock, now: Clock) -> Row:
    block = repo.get(sessions, id)
    row = plans.current(repo)
    if not row or row["id"] != block["version_id"] or block["starts_at"] <= now:
        raise conflict("Only future current sessions can be locked or unlocked.")
    return public(repo.update(sessions, block, data.revision, dict(locked=data.locked)))
