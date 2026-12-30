"""Student-only controller. Never registered with the read-only mock dispatcher."""

from dataclasses import replace
from datetime import datetime, timedelta
from time import monotonic
from uuid import UUID, uuid4

from anyio import from_thread
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1 import recovery, schedule
from app.api.v1.academic import Key, Store
from app.api.v1.identity import DB, Principal, current, guard
from app.api.v1.risks import Scope as RiskScope
from app.api.v1.risks import risks
from app.api.v1.schedule import Clock
from app.db.schedule import events, versions
from app.repositories import schedule as plans
from app.repositories.academic import Records, Row, conflict, fingerprint
from app.scheduling.calendar import minute
from app.scheduling.engine import generate
from app.scheduling.model import Proposal, Review, Snapshot
from app.scheduling.recovery import compare
from app.scheduling.validator import validate
from app.schemas.proposals import (
    Exact,
    Lookup,
    Option,
    Receipt,
    Recent,
    RecoveryCall,
    Result,
    Scope,
    Summary,
)
from app.services import proposal_limits as limits


def budget(db: Session) -> None:
    db.execute(text("SET LOCAL statement_timeout = 1500"))
    db.execute(text("SET LOCAL lock_timeout = 500"))


def start(request: Request, db: DB) -> None:
    if request.query_params or int(request.headers.get("content-length", "0")) > 4096:
        raise HTTPException(413, "Invalid request size.")
    request.state.begin = monotonic()
    budget(db)


router = APIRouter(
    prefix="/api/v1/agent", dependencies=[Depends(guard), Depends(start)]
)


def receipt(repo: Records, row: Row, now: datetime) -> Receipt:
    group = "evidence" in row
    if group:
        info = recovery.present(repo, row, now)
        decided = bool(info["receipt"])
        options = info["options"]
        blocked = not options
        partial = any(o["partial"] for o in options)
    else:
        info = schedule.view(repo, row, now)
        decided = row["state"] != "draft"
        blocked = row["result"]["state"] not in ("partial", "complete")
        partial = row["result"]["state"] == "partial"
    return Receipt(
        name="generate_recovery_plan" if group else "generate_schedule",
        id=str(row["id"]),
        digest=info["digest"],
        expires_at=row["expires_at"],
        state="decided"
        if decided
        else "expired"
        if now >= row["expires_at"]
        else "stale"
        if info["stale"]
        else "blocked"
        if blocked
        else "partial"
        if partial
        else "ready",
    )


def outstanding(repo: Records, now: datetime) -> list[Row]:
    rows = []
    for row in repo.rows(versions, state="draft", event_id=None):
        if row["expires_at"] > now and row["fingerprint"] != fingerprint(
            dict(days=row["snapshot"]["days"])
        ):
            rows.append(row)
    for event in repo.rows(events, receipt=None):
        e = event["evidence"]
        if event["expires_at"] > now and event["fingerprint"] != fingerprint(
            {k: e[k] for k in ("days", "reason", "revision", "base_id")}
        ):
            rows.append(event)
    return sorted(rows, key=lambda x: x["created_at"], reverse=True)


@router.get("/recent-drafts")
def recent(repo: Store, now: Clock) -> Recent:
    return Recent(drafts=[receipt(repo, r, now) for r in outstanding(repo, now)])


def lookup(repo: Records, query: Lookup, now: datetime) -> Result:
    key = UUID(query.operation)
    group = query.name == "generate_recovery_plan"
    table = events if group else versions
    rows = repo.rows(table, creation_key=key)
    if rows and (group or not rows[0]["event_id"]):
        return Result(outcome="committed", receipt=receipt(repo, rows[0], now))
    with limits.mutex:
        running = limits.workers.get(repo.user.id) == key
    return Result(outcome="in_flight" if running else "unknown")


@router.post("/proposal-status")
def status(repo: Store, query: Lookup, now: Clock) -> Result:
    return lookup(repo, query, now)


def context_digest(s: Snapshot) -> str:
    normalized = replace(s, clock=s.clock.replace(second=0, microsecond=0))
    return fingerprint(
        dict(
            snapshot=plans.snapshots.dump_python(normalized, mode="json"),
            engine=plans.ENGINE,
            tz=plans.TZ,
        )
    )


def capture(repo: Store, data: Scope, now: datetime) -> Snapshot:
    s = schedule.capture(repo, data.call.args.days, now)
    if (s.revision, s.base) != (data.revision, data.base_id) or (
        isinstance(data.call, RecoveryCall) and not s.base
    ):
        raise conflict("Review the current plan and revision first.")
    return s


def identity(data: Exact) -> Row:
    return dict(
        namespace="assisted-v1",
        **data.model_dump(exclude={"call": {"id"}, "ticket": True}),
    )


@router.post("/proposal-scope")
def prepare(
    repo: Store, data: Scope, key: Key, principal: Principal, now: Clock
) -> Exact:
    try:
        s = capture(repo, data, now)
    except Review:
        raise conflict("Review planning constraints.") from None
    exact = Exact(
        **data.model_dump(),
        timezone=s.zone,
        context=context_digest(s),
        context_minute=now.isoformat(),
        ticket=str(uuid4()),
    )
    limits.prepare(repo.user.id, key, principal[1].id, fingerprint(exact.model_dump()))
    return exact


def check(request: Request, expiry: float) -> None:
    now = monotonic()
    if now >= expiry or now - request.state.begin > 5:
        raise TimeoutError
    if from_thread.run(request.is_disconnected):
        raise InterruptedError


def option(p: Proposal, stats: Row) -> Option:
    return Option(
        strategy=stats.get("strategy", "schedule"),
        reserved=sum(b.reserved for b in p.balances),
        placed=sum(b.placed for b in p.balances),
        unallocated=sum(b.outstanding or 0 for b in p.balances),
        retained=stats.get("retained"),
        moved=stats.get("moved"),
    )


def publish(db: Session) -> None:
    db.commit()


def reconcile(request: Request, query: Lookup, now: datetime) -> Result:
    try:
        with Session(request.app.state.engine) as fresh:
            budget(fresh)
            user, _ = current(request, fresh)
            result = lookup(Records(fresh, user), query, now)
            fresh.commit()
            if result.receipt:
                return result
    except SQLAlchemyError:
        pass
    return Result(outcome="unknown")


@router.post("/proposal-intents")
def propose(
    request: Request,
    response: Response,
    repo: Store,
    data: Exact,
    key: Key,
    principal: Principal,
    now: Clock,
) -> Result:
    owner = repo.user.id
    group = isinstance(data.call, RecoveryCall)
    body = identity(data)
    prior = plans.replay(repo, key, body, group)
    if prior:
        return Result(outcome="committed", receipt=receipt(repo, prior, now))
    expiry = limits.consume(owner, key, principal[1].id, fingerprint(data.model_dump()))
    with limits.worker(owner, key, True):
        db = repo.db
        try:
            check(request, expiry)
            s = capture(repo, data, now)
            if s.zone != data.timezone or context_digest(s) != data.context:
                raise conflict()
            if len(outstanding(repo, now)) >= 4:
                raise conflict("Review existing drafts first.")
            if group:
                summary, old, risk = recovery.context(repo, s)
            else:
                risk = risks(repo, now, RiskScope(days=s.days))
            db.commit()
            t = monotonic()
            if group:
                choices = [] if summary["outside"] else compare(s, old, risk)
            else:
                choices = [({}, generate(s))]
            for _, p in choices:
                validate(s, p)
            if monotonic() - t > 3:
                raise TimeoutError
            check(request, expiry)
            report = Summary(
                name=data.call.name,
                days=s.days,
                revision=s.revision,
                timezone=s.zone,
                assessed_at=now,
                known=risk["known_minutes"],
                unknown=risk["unknown"],
                evidence=risk["evidence"],
                options=[option(p, stats) for stats, p in choices],
            )
            if len(report.model_dump_json().encode()) > 16384:
                raise Review()
            budget(db)
            db.expire_all()
            user, session = current(request, db)
            if user.id != owner or session.id != principal[1].id:
                raise HTTPException(401, "Sign in again.")
            plans.relock(repo, s)
            prior = plans.replay(repo, key, body, group)
            if prior:
                return Result(outcome="committed", receipt=receipt(repo, prior, now))
            live = now + timedelta(seconds=monotonic() - request.state.begin)
            fresh = capture(repo, data, live)
            if context_digest(fresh) != data.context or replace(fresh, clock=now) != s:
                raise conflict()
            check(request, expiry)
            if isinstance(data.call, RecoveryCall):
                manual = dict(
                    days=s.days,
                    base_id=s.base,
                    revision=s.revision,
                    reason=data.call.args.reason,
                )
                row = recovery.store_group(
                    repo, key, s, manual, summary, old, choices, operation=body
                )
            else:
                row = plans.store(repo, s, choices[0][1], key, body)
            result = Result(
                outcome="committed", receipt=receipt(repo, row, live), summary=report
            )
            if len(result.model_dump_json().encode()) > 32768:
                raise Review()
            check(request, expiry)
            end = now + timedelta(seconds=monotonic() - request.state.begin)
            if end >= row["expires_at"] or minute(end) != minute(now):
                raise conflict()
            try:
                publish(db)
            except Exception:
                db.invalidate()
                return reconcile(
                    request, Lookup(operation=str(key), name=data.call.name), end
                )
            return result
        except Review:
            raise conflict("Review workload and planning constraints.") from None
        except (TimeoutError, InterruptedError, SQLAlchemyError) as err:
            db.rollback()
            response.status_code = 409
            return Result(
                outcome="cancelled"
                if isinstance(err, InterruptedError)
                else "rolled_back"
            )
        finally:
            db.rollback()
