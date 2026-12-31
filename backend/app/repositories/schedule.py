"""Persist reviewed values under the authenticated owner lock."""

from datetime import datetime, timedelta
from importlib.metadata import version
from pathlib import Path
from uuid import UUID
from zoneinfo import TZPATH

from pydantic import TypeAdapter
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session as Database

from app.db.models import User
from app.db.schedule import events, sessions, versions
from app.repositories.academic import Records, Row, conflict, fingerprint
from app.scheduling.calendar import boundaries, instant, minute
from app.scheduling.model import Proposal, Review, Session, Snapshot

ENGINE = "greedy-3"


def provenance() -> str:
    for path in TZPATH:
        source = Path(path) / "tzdata.zi"
        if source.is_file():
            with source.open() as f:
                return f.readline().strip()[:80]
    return "system or tzdata " + version("tzdata")


TZ = provenance()
snapshots = TypeAdapter(Snapshot)
proposals = TypeAdapter(Proposal)


def current(repo: Records) -> Row | None:
    rows = repo.rows(versions, state="active")
    return rows[0] if rows else None


def held(repo: Records, base: Row | None, s: Snapshot) -> tuple[Session, ...]:
    if not base:
        return ()
    floor = boundaries(s)[0] - s.rest
    now = minute(s.clock)
    prior = snapshots.validate_python(base["snapshot"])
    result = [
        r for r in prior.reservations if r.end <= minute(prior.clock) and r.end > floor
    ]
    for row in repo.rows(sessions, version_id=base["id"]):
        a, b = minute(row["starts_at"]), minute(row["ends_at"])
        if b > floor and (a <= now or row["locked"]):
            result.append(
                Session(a, b, str(row["subtask_id"] or row["assignment_id"]), True)
            )
    if len(result) > 512:
        raise Review("Too many reservations. Review the current plan.")
    return tuple(sorted(result))


def relock(repo: Records, s: Snapshot) -> None:
    owner = repo.db.get(
        User, repo.user.id, with_for_update=True, populate_existing=True
    )
    if (
        not owner
        or owner.account_status != "active"
        or owner.planning_revision != s.revision
    ):
        raise conflict("Academic inputs changed. Regenerate.")
    active = current(repo)
    if (str(active["id"]) if active else None) != s.base:
        raise conflict("Active plan changed. Regenerate.")


def store(
    repo: Records,
    s: Snapshot,
    p: Proposal,
    key: UUID,
    body: Row,
    event_id: UUID | None = None,
    strategy: str | None = None,
) -> Row:
    snapshot = snapshots.dump_python(s, mode="json")
    result = proposals.dump_python(p, mode="json")
    digest = fingerprint(snapshot)
    expiry = min(
        [s.clock + timedelta(minutes=30)]
        + [instant(x.start) for x in p.sessions if instant(x.start) > s.clock]
    )
    record = dict(
        user_id=repo.user.id,
        event_id=event_id,
        strategy=strategy,
        base_id=UUID(s.base) if s.base else None,
        planning_revision=s.revision,
        snapshot=snapshot,
        result=result,
        engine=ENGINE,
        tz_source=TZ,
        input_digest=digest,
        content_digest=fingerprint(dict(inputs=digest, result=result)),
        creation_key=key,
        fingerprint=fingerprint(body),
        expires_at=expiry,
    )
    row = dict(
        repo.db.execute(versions.insert().values(**record).returning(versions))
        .mappings()
        .one()
    )
    tasks = {t.key: t for t in s.tasks}
    blocks = []
    for r in p.sessions:
        assignment = tasks[r.task].assignment
        blocks.append(
            dict(
                user_id=repo.user.id,
                version_id=row["id"],
                assignment_id=UUID(assignment),
                subtask_id=UUID(r.task) if r.task != assignment else None,
                starts_at=instant(r.start),
                ends_at=instant(r.end),
                locked=r.fixed,
                logical_key=fingerprint(dict(task=r.task, start=r.start, end=r.end)),
            )
        )
    if blocks:
        repo.db.execute(sessions.insert(), blocks)
    return row


def decide(
    repo: Records, row: Row, action: str, key: UUID, digest: str, clock: datetime
) -> Row:
    active = current(repo)
    if action == "active" and active:
        repo.db.execute(
            versions.update()
            .where(versions.c.user_id == repo.user.id, versions.c.id == active["id"])
            .values(state="superseded")
        )
    return dict(
        repo.db.execute(
            versions.update()
            .where(
                versions.c.user_id == repo.user.id,
                versions.c.id == row["id"],
                versions.c.state == "draft",
            )
            .values(
                state=action, decision_key=key, decision_hash=digest, decided_at=clock
            )
            .returning(versions)
        )
        .mappings()
        .one()
    )


def cleanup(db: Database, clock: datetime) -> None:
    db.execute(events.delete().where(events.c.purge_after <= clock))
    cutoff = clock - timedelta(days=7)
    db.execute(
        versions.delete().where(
            or_(
                and_(versions.c.state == "draft", versions.c.expires_at <= cutoff),
                and_(versions.c.state == "rejected", versions.c.decided_at <= cutoff),
            )
        )
    )


def referenced(repo: Records, id: UUID) -> bool:
    return (
        repo.db.scalar(
            select(sessions.c.id)
            .where(
                sessions.c.user_id == repo.user.id,
                or_(sessions.c.assignment_id == id, sessions.c.subtask_id == id),
            )
            .limit(1)
        )
        is not None
    )


def replay(repo: Records, key: UUID, body: Row, group: bool) -> Row | None:
    """Check both namespaces under the existing owner lock."""
    target, other = (events, versions) if group else (versions, events)
    if repo.rows(other, creation_key=key):
        raise conflict("Operation key already used.")
    return repo.replay(target, key, body)
