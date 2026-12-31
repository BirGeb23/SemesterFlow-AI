"""Scripted proposal calls are data. Only the session-bound controller may run them."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.agent import Count, Key, Strict

type Reason = Literal["missed", "availability", "effort", "deadline", "multiple"]
type Tool = Literal["generate_schedule", "generate_recovery_plan"]
type Identifier = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")]
type Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Days(Strict):
    days: int = Field(ge=1, le=14)


class Recovery(Days):
    reason: Reason


class ScheduleCall(Strict):
    id: Identifier
    name: Literal["generate_schedule"]
    args: Days


class RecoveryCall(Strict):
    id: Identifier
    name: Literal["generate_recovery_plan"]
    args: Recovery


class Scope(Strict):
    call: ScheduleCall | RecoveryCall = Field(discriminator="name")
    revision: Count
    base_id: Key | None


class Exact(Scope):
    timezone: str = Field(min_length=1, max_length=64)
    context: Digest
    context_minute: str = Field(max_length=40)
    ticket: Key


class Lookup(Strict):
    operation: Key
    name: Tool


class Option(Strict):
    strategy: Literal["routine", "deadlines", "schedule"]
    reserved: Count
    placed: Count
    unallocated: Count
    retained: Count | None = None
    moved: Count | None = None


class Summary(Strict):
    name: Tool
    days: int = Field(ge=1, le=14)
    revision: Count
    timezone: str
    assessed_at: datetime
    known: Count
    unknown: Count
    evidence: list[str]
    options: list[Option] = Field(max_length=2)


class Receipt(Strict):
    name: Tool
    id: Key
    digest: Digest
    expires_at: datetime
    state: Literal["ready", "partial", "blocked", "stale", "expired", "decided"]


class Result(Strict):
    outcome: Literal["committed", "unknown", "in_flight", "rolled_back", "cancelled"]
    receipt: Receipt | None = None
    summary: Summary | None = None


class Recent(Strict):
    drafts: list[Receipt] = Field(max_length=4)
