"""One bounded offline mock exchange, only mounted with local emulator auth."""

from collections.abc import Iterator
from threading import BoundedSemaphore
from time import monotonic

from anyio import from_thread
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text

from app.api.v1.academic import Store
from app.api.v1.identity import DB, current, guard
from app.api.v1.risks import Scope, analysis
from app.api.v1.schedule import Clock
from app.repositories.schedule import relock
from app.scheduling.calendar import boundaries, instant
from app.schemas.agent import Report, Script
from app.services.agent import Context, Denied, dispatch

slots = BoundedSemaphore(2)


def admission(request: Request, db: DB) -> Iterator[None]:
    if request.query_params or int(request.headers.get("content-length", "0")) > 4096:
        raise HTTPException(422, "Invalid tool request.")
    if not slots.acquire(False):
        raise HTTPException(429, "Busy. Try again later.")
    try:
        request.state.until = monotonic() + 5
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SET LOCAL statement_timeout = 1500"))
        yield
    finally:
        slots.release()


router = APIRouter(
    prefix="/api/v1",
    dependencies=[Depends(guard), Depends(admission, scope="function")],
)


def checkpoint(request: Request) -> None:
    if monotonic() > request.state.until:
        raise TimeoutError
    if from_thread.run(request.is_disconnected):
        raise HTTPException(409, "Review cancelled.")


@router.post("/agent/mock")
def exchange(request: Request, script: Script, repo: Store, now: Clock) -> Report:
    if script.cancelled:
        raise HTTPException(409, "Review cancelled.")
    if script.revision is not None and script.revision != repo.user.planning_revision:
        raise HTTPException(409, "Academic inputs changed. Refresh the workspace.")
    try:
        checkpoint(request)
        ctx = Context(*analysis(repo, now, Scope(days=script.days)))
        s = ctx.snapshot
        answers = []
        for call in script.calls:
            checkpoint(request)
            answers.append(dispatch(ctx, call))
        report = Report(
            revision=s.revision,
            timezone=s.zone,
            as_of=now,
            through=instant(boundaries(s)[-1]),
            days=s.days,
            answers=answers,
        )
        if len(report.model_dump_json().encode()) > 32768:
            raise OverflowError
        checkpoint(request)
        relock(repo, s)
        if current(request, repo.db)[0].id != repo.user.id:
            raise Denied
        checkpoint(request)
        return report
    except TimeoutError:
        raise HTTPException(504, "Review timed out.") from None
    except Denied:
        raise HTTPException(404, "Record unavailable.") from None
    except (ValueError, KeyError, OverflowError, TypeError):
        raise HTTPException(409, "Cannot verify the requested review.") from None
