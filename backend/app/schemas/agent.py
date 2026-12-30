"""Closed mock Gemini call and projection contracts. No free-form prompt field."""

from datetime import date
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Count = Annotated[int, Field(ge=0)]
Key = Annotated[
    str,
    Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]
Name = Literal[
    "get_academic_records",
    "get_upcoming_deadlines",
    "get_available_time",
    "get_remaining_workload",
    "get_deadline_risks",
]


class Strict(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", allow_inf_nan=False, revalidate_instances="always"
    )


class Page(Strict):
    offset: int = Field(default=0, ge=0, le=10000)
    limit: int = Field(default=10, ge=1, le=20)


class Records(Page):
    course_id: Key | None = None
    assignment_id: Key | None = None
    kind: Literal["course", "assignment", "subtask"] | None = None


class Call(Strict):
    id: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,31}$")
    name: Name
    args: dict[str, object]

    def parameters(self) -> Strict:
        schema: type[Strict] = {
            "get_academic_records": Records,
            "get_upcoming_deadlines": Page,
        }.get(self.name, Strict)
        return schema.model_validate(self.args)


class Script(Strict):
    days: int = Field(default=7, ge=1, le=14)
    revision: Count | None = None
    calls: list[Call] = Field(min_length=1, max_length=5)
    cancelled: bool = False

    @model_validator(mode="after")
    def check(self) -> Self:
        for c in self.calls:
            c.parameters()
        if len({c.id for c in self.calls}) != len(self.calls) or len(
            {c.name for c in self.calls}
        ) != len(self.calls):
            raise ValueError("Repeated call")
        return self


class Record(Strict):
    kind: Literal["course", "assignment", "subtask"]
    id: UUID
    parent: UUID | None
    title: str = Field(min_length=1, max_length=200)


class Deadline(Strict):
    id: UUID
    title: str = Field(min_length=1, max_length=200)
    status: Literal["overdue", "upcoming", "unresolved"]
    due_at: AwareDatetime | None
    zone: str | None
    pending_date: date | None


class Coverage(Strict):
    total: Count
    next_offset: Count | None
    offset: Count


class Academic(Coverage):
    items: list[Record] = Field(max_length=20)


class Deadlines(Coverage):
    items: list[Deadline] = Field(max_length=20)


class Work(Strict):
    known_minutes: Count
    unknown: Count


class Available(Strict):
    coverage: str = Field(max_length=48)
    declared_minutes: Count | None
    longest_session: Count | None
    upper_bound: Count | None
    required_break: Count


Evidence = Literal[
    "missing_information",
    "deadline_shortage",
    "overall_shortage",
    "verified_fit",
    "undetermined",
    "heuristic_gap",
]


class Risk(Strict):
    urgency: Literal["critical", "high", "moderate", "low", "review", "empty"]
    plan_status: Literal["none", "stale", "gap", "partial", "complete"]
    evidence: list[Evidence] = Field(max_length=6)
    reasons: list[Annotated[str, Field(pattern=r"^[a-z_]{1,48}$")]] = Field(
        max_length=24
    )
    overall_shortage: Count | None
    minimum_shortage: Count | None


class Answer(Strict):
    id: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,31}$")
    name: Name
    result: Academic | Deadlines | Available | Work | Risk


class Report(Strict):
    revision: Count
    timezone: str = Field(max_length=100)
    as_of: AwareDatetime
    through: AwareDatetime
    days: int = Field(ge=1, le=14)
    scope: Literal["open coursework across active terms"] = (
        "open coursework across active terms"
    )
    answers: list[Answer] = Field(min_length=1, max_length=5)
