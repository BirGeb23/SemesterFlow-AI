"""Owner-serialized recovery previews and single-use group decisions."""

from dataclasses import asdict, replace
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from pydantic import Field, StrictInt

from app.api.v1.academic import Key, Store
from app.api.v1.availability import workspace
from app.api.v1.identity import guard
from app.api.v1.risks import Scope, risks
from app.api.v1.schedule import Clock, Decision, Horizon, capture, view
from app.db.schedule import events, versions
from app.repositories import schedule as plans
from app.repositories.academic import Row, conflict, fingerprint
from app.scheduling.calendar import boundaries, instant, minute
from app.scheduling.model import Proposal, Review, Session, Snapshot
from app.scheduling.recovery import compare, measure
from app.services.proposal_limits import worker

router = APIRouter(prefix="/api/v1/recovery", dependencies=[Depends(guard)])


class Request(Horizon):
    base_id: UUID
    revision: StrictInt = Field(ge=0)
    reason: Literal["missed", "availability", "effort", "deadline", "multiple"]


class Apply(Decision):
    option_id: UUID


def blocks(row: Row) -> tuple[Session, ...]:
    return tuple(
        sorted(
            Session(
                minute(b["starts_at"]),
                minute(b["ends_at"]),
                str(b["subtask_id"] or b["assignment_id"]),
                b["locked"],
            )
            for b in row["sessions"]
        )
    )


def context(repo: Store, s: Snapshot) -> tuple[Row, tuple[Session, ...], Row]:
    active = plans.current(repo)
    if not active or str(active["id"]) != s.base:
        raise Review("Create or reload your active schedule first.")
    info = view(repo, active, s.clock)
    old = blocks(info)
    end = boundaries(s)[-1]
    outside = [asdict(b) for b in old if b.end > end]
    risk = risks(repo, s.clock, Scope(days=s.days))
    if not outside and risk["coverage"] in (
        "partial_record",
        "ambiguous_time",
        "reservation_conflict",
    ):
        raise Review("Review time precision, time zone or conflicting locks.")
    assignments = {t.assignment for t in s.tasks}
    actual = sum(
        a["actual_minutes"]
        for a in workspace(repo)["assignments"]
        if str(a["id"]) in assignments
    )
    summary = {
        k: risk[k]
        for k in (
            "timezone",
            "start_date",
            "end_date",
            "coverage",
            "assumptions",
            "in_range_known",
            "unknown",
            "capacity",
            "minimum_shortage",
            "overall_shortage",
            "reasons",
            "urgency",
        )
    }
    for group in ("records", "deadlines"):
        summary[group] = [
            {k: v for k, v in item.items() if k != "remaining_minutes"}
            for item in risk[group]
        ]
    # Rank only comparable current options. Staleness describes the old plan.
    summary["reasons"] = [r for r in risk["reasons"] if r != "stale_plan"]
    summary.update(
        actual=actual,
        old=[asdict(b) for b in old],
        baseline_stale=info["stale"],
        outside=outside,
    )
    return jsonable_encoder(summary), old, risk


def present(repo: Store, event: Row, now: datetime) -> Row:
    data = event["evidence"]
    active = plans.current(repo)
    stale = (
        not active
        or active["id"] != event["base_id"]
        or data["revision"] != repo.user.planning_revision
        or now >= event["expires_at"]
    )
    return dict(
        **data,
        id=event["id"],
        digest=event["digest"],
        expires_at=event["expires_at"],
        stale=bool(stale and not event["receipt"]),
        receipt=event["receipt"],
    )


@router.post("/preview", status_code=201)
def preview(repo: Store, key: Key, data: Request, now: Clock) -> Row:
    body = data.model_dump(mode="json")
    replay = plans.replay(repo, key, body, True)
    if replay:
        return present(repo, replay, now)
    with worker(repo.user.id, key):
        try:
            s = capture(repo, data.days, now)
            if s.base != str(data.base_id) or s.revision != data.revision:
                raise Review("Active plan or facts changed. Reload.")
            summary, old, risk = context(repo, s)
            repo.db.commit()
            choices = [] if summary["outside"] else compare(s, old, risk)
            plans.relock(repo, s)
            replay = plans.replay(repo, key, body, True)
            if replay:
                return present(repo, replay, now)
            event = store_group(repo, key, s, body, summary, old, choices)
            result = present(repo, event, now)
            repo.db.commit()
            return result
        except Review as e:
            raise conflict(str(e)) from None
        finally:
            repo.db.rollback()


def store_group(
    repo: Store,
    key: UUID,
    s: Snapshot,
    body: Row,
    summary: Row,
    old: tuple[Session, ...],
    choices: list[tuple[Row, Proposal]],
    operation: Row | None = None,
) -> Row:
    now = s.clock
    event_id = uuid4()
    expiry = min(
        [now + timedelta(minutes=30), instant(boundaries(s)[1])]
        + [instant(b.start) for b in old if instant(b.start) > now]
    )
    if any(b.start <= minute(now) < b.end for b in old):
        expiry = min(expiry, instant(minute(now) + 1))
    options = []
    for stats, p in choices:
        row = plans.store(repo, s, p, uuid4(), body, event_id, stats["strategy"])
        expiry = min(expiry, row["expires_at"])
        options.append(dict(**stats, id=str(row["id"]), content=row["content_digest"]))
    # Keep sibling retention aligned with the earliest group expiry.
    repo.db.execute(
        versions.update()
        .where(versions.c.event_id == event_id)
        .values(expires_at=expiry)
    )
    data_json = jsonable_encoder(
        dict(
            **body,
            summary=summary,
            options=options,
            engine=plans.ENGINE,
            tz=plans.TZ,
            assessed_at=now,
        )
    )
    digest = fingerprint(
        dict(event=event_id, owner=s.owner, evidence=data_json, expiry=expiry)
    )
    event = dict(
        repo.db.execute(
            events.insert()
            .values(
                id=event_id,
                user_id=repo.user.id,
                creation_key=key,
                fingerprint=fingerprint(operation or body),
                base_id=UUID(body["base_id"]),
                evidence=data_json,
                digest=digest,
                expires_at=expiry,
                purge_after=expiry + timedelta(days=7),
            )
            .returning(events)
        )
        .mappings()
        .one()
    )
    return event


@router.get("/{id}")
def detail(repo: Store, id: UUID, now: Clock) -> Row:
    return present(repo, repo.get(events, id), now)


def verify(repo: Store, event: Row, row: Row, data: Apply, now: datetime) -> None:
    evidence = event["evidence"]
    if present(repo, event, now)["stale"] or row["state"] != "draft":
        raise Review("Expired or stale. Regenerate recovery.")
    old = plans.snapshots.validate_python(row["snapshot"])
    fresh = capture(repo, old.days, now)
    summary, baseline, risk = context(repo, fresh)
    p = plans.proposals.validate_python(row["result"])
    content = fingerprint(
        dict(inputs=fingerprint(row["snapshot"]), result=row["result"])
    )
    if (
        replace(fresh, clock=old.clock) != old
        or summary != evidence["summary"]
        or row["engine"] != plans.ENGINE
        or row["tz_source"] != plans.TZ
        or row["base_id"] != event["base_id"]
        or row["expires_at"] <= now
        or row["input_digest"] != fingerprint(row["snapshot"])
        or row["content_digest"] != content
        or row["planning_revision"] != fresh.revision
        or blocks(view(repo, row, now)) != p.sessions
        or any(not b.fixed and b.start <= minute(now) for b in p.sessions)
        or any(b.start <= minute(now) < b.end for b in fresh.reservations)
        and minute(old.clock) != minute(now)
    ):
        raise Review("Facts or timing changed. Regenerate recovery.")
    # Recheck the generation buffer at proposal time. Live facts, reservations,
    # future starts, running credit and the time-dependent proof are checked above.
    stats = measure(old, baseline, p, risk)
    expected = jsonable_encoder(
        dict(**stats, strategy=row["strategy"], id=str(row["id"]), content=content)
    )
    if expected not in evidence["options"]:
        raise Review("The comparison changed. Regenerate.")
    if stats["partial"] and not data.acknowledge_partial:
        raise Review("Acknowledge unresolved work first.")


def decide(repo: Store, id: UUID, key: UUID, data: Decision, now: datetime) -> Row:
    event = repo.get(events, id)
    choice = data.option_id if isinstance(data, Apply) else None
    identity = fingerprint(dict(event=id, body=data.model_dump()))
    if event["receipt"]:
        if event["decision_key"] == key and event["decision_hash"] == identity:
            return dict(event["receipt"])
        raise conflict("Recovery already decided.")
    if repo.rows(events, decision_key=key) or repo.rows(versions, decision_key=key):
        raise conflict("Decision key reused.")
    if data.digest != event["digest"] or data.digest != fingerprint(
        dict(
            event=id,
            owner=str(repo.user.id),
            evidence=event["evidence"],
            expiry=event["expires_at"],
        )
    ):
        raise conflict("Review the exact recovery comparison.")
    if isinstance(data, Apply):
        selected = repo.get(versions, data.option_id)
        if selected["event_id"] != id:
            raise conflict()
        try:
            verify(repo, event, selected, data, now)
        except Review as e:
            raise conflict(str(e)) from None
        plans.decide(repo, selected, "active", key, identity, now)
    repo.db.execute(
        versions.update()
        .where(
            versions.c.event_id == id,
            versions.c.user_id == repo.user.id,
            versions.c.state == "draft",
        )
        .values(state="rejected", decided_at=now)
    )
    receipt = dict(
        id=str(id),
        decision="applied" if choice else "rejected",
        selected=str(choice) if choice else None,
        decided_at=now.isoformat(),
    )
    repo.db.execute(
        events.update()
        .where(events.c.id == id, events.c.user_id == repo.user.id)
        .values(
            decision_key=key,
            decision_hash=identity,
            receipt=receipt,
            purge_after=None if choice else now + timedelta(days=7),
        )
    )
    return receipt


@router.post("/{id}/apply")
def apply(repo: Store, id: UUID, key: Key, data: Apply, now: Clock) -> Row:
    return decide(repo, id, key, data, now)


@router.post("/{id}/reject")
def reject(repo: Store, id: UUID, key: Key, data: Decision, now: Clock) -> Row:
    return decide(repo, id, key, data, now)
