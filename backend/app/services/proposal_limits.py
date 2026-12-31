"""Single-process admission. Only PostgreSQL can attest to a durable draft."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from threading import BoundedSemaphore, Lock
from time import monotonic
from uuid import UUID

from fastapi import HTTPException

capacity = BoundedSemaphore(2)
mutex = Lock()
workers: dict[UUID, UUID] = {}
starts: dict[UUID, list[float]] = {}


@dataclass(frozen=True)
class Intent:
    operation: UUID
    session: UUID | None
    digest: str
    expires: float


pending: dict[UUID, Intent] = {}


def prepare(owner: UUID, key: UUID, session: UUID | None, digest: str) -> None:
    with mutex:
        now = monotonic()
        for uid in list(pending):
            if pending[uid].expires <= now:
                del pending[uid]
        if owner in workers or (owner not in pending and len(pending) >= 64):
            raise HTTPException(429, "Busy. Check existing drafts.")
        pending[owner] = Intent(key, session, digest, now + 60)


def consume(owner: UUID, key: UUID, session: UUID | None, digest: str) -> float:
    with mutex:
        intent = pending.get(owner)
        if (
            not intent
            or (intent.operation, intent.session, intent.digest)
            != (key, session, digest)
            or monotonic() >= intent.expires
        ):
            raise HTTPException(409, "Refresh the draft scope before requesting.")
        del pending[owner]
        return intent.expires


@contextmanager
def worker(owner: UUID, key: UUID, assisted: bool = False) -> Iterator[None]:
    with mutex:
        now = monotonic()
        for uid in list(starts):
            if starts[uid][-1] <= now - 60:
                del starts[uid]
        recent = [t for t in starts.get(owner, []) if t > now - 60]
        if (
            owner in workers
            or (assisted and len(recent) >= 6)
            or not capacity.acquire(False)
        ):
            raise HTTPException(429, "Scheduling busy. Check existing drafts.")
        workers[owner] = key
        if assisted:
            starts[owner] = [*recent, now]
    try:
        yield
    finally:
        with mutex:
            del workers[owner]
            capacity.release()
