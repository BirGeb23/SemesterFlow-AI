"""Immutable, owner-scoped values. All integer instants are UTC epoch minutes."""

from dataclasses import dataclass
from datetime import date, datetime, time


class Review(ValueError):
    """Safe correction message for ambiguous or conflicting inputs."""


@dataclass(frozen=True, order=True)
class Span:
    start: int
    end: int
    kind: str = "available"


@dataclass(frozen=True)
class Rule:
    weekday: int
    start: time
    end: time
    overnight: bool
    zone: str
    since: date
    until: date | None
    kind: str


@dataclass(frozen=True)
class Task:
    key: str
    assignment: str
    minutes: int | None
    due: int | None
    priority: int = 1
    requires: tuple[str, ...] = ()
    pending_date: bool = False
    review: bool = False


@dataclass(frozen=True, order=True)
class Session:
    start: int
    end: int
    task: str
    fixed: bool = False


@dataclass(frozen=True)
class Snapshot:
    owner: str
    revision: int
    base: str | None
    clock: datetime
    zone: str
    days: int
    tasks: tuple[Task, ...]
    rules: tuple[Rule, ...] = ()
    intervals: tuple[Span, ...] = ()
    reservations: tuple[Session, ...] = ()
    minimum: int = 25
    preferred: int = 50
    maximum: int = 90
    rest: int = 10
    cap: int = 240


@dataclass(frozen=True)
class Balance:
    task: str
    pending: int | None
    reserved: int
    placed: int
    outstanding: int | None
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Proposal:
    owner: str
    sessions: tuple[Session, ...]
    balances: tuple[Balance, ...]
    state: str
    unknown: int
    protected: tuple[Span, ...]
    candidates: int = 0
    repairs: int = 0
