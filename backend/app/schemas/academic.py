from datetime import UTC, date, datetime, time
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StringConstraints,
)

from app.repositories.academic import Row

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Minutes = Annotated[StrictInt, Field(gt=0, le=10_000_000)]
Revision = Annotated[StrictInt, Field(ge=1)]
Priority = Literal["low", "normal", "high"]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Term(Form):
    title: Title
    starts_on: date
    ends_on: date


class Course(Form):
    title: Title
    term_id: UUID
    code: str | None = Field(None, max_length=40)


class Deadline(Form):
    day: date
    clock: time | None = None
    zone: str | None = Field(None, max_length=64)
    fold: Literal[0, 1] | None = None

    def instant(self) -> datetime:
        if not self.zone or not self.clock or self.clock.tzinfo:
            raise HTTPException(422, "Enter a local time and IANA time zone.")
        try:
            zone = ZoneInfo(self.zone)
        except (ZoneInfoNotFoundError, ValueError):
            raise HTTPException(422, "Unknown time zone.") from None
        local = datetime.combine(self.day, self.clock)
        try:
            choices = [
                local.replace(tzinfo=zone, fold=i).astimezone(UTC) for i in (0, 1)
            ]
        except OverflowError:
            raise HTTPException(422, "Date outside supported range.") from None
        if choices[0].astimezone(zone).replace(tzinfo=None) != local:
            raise HTTPException(
                422, "This local time does not exist. Choose another time."
            )
        if choices[0] != choices[1] and self.fold is None:
            raise HTTPException(
                422, "Repeated local time. Choose first or second occurrence."
            )
        return choices[self.fold or 0]


class Assignment(Form):
    course_id: UUID
    title: Title
    priority: Priority = "normal"
    initial_estimate_minutes: Minutes | None = None
    deadline: Deadline | None = None


class Patch(Form):
    completed: StrictBool | None = None
    remaining_estimate_minutes: Minutes | None = None
    revision: Revision
    title: Title | None = None
    archived: bool | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    code: str | None = Field(None, max_length=40)
    priority: Priority | None = None
    deadline: Deadline | None = None


class Removal(Form):
    revision: Revision
    confirmation: Literal["DELETE"]


def normalize(data: Row) -> Row:
    if "deadline" in data:
        due = (
            Deadline.model_validate(data.pop("deadline") or {})
            if data["deadline"]
            else None
        )
        data.pop("deadline", None)
        confirmed = due if due and due.clock else None
        data.update(
            due_at=confirmed.instant() if confirmed else None,
            due_zone=confirmed.zone if confirmed else None,
            pending_due_date=due.day if due and not confirmed else None,
        )
    if "starts_on" in data and data["ends_on"] < data["starts_on"]:
        raise HTTPException(422, "End date must follow or equal start date.")
    return data


class Log(Form):
    subtask_id: UUID | None = None
    revision: Revision
    actual_minutes: Minutes
    worked_at: AwareDatetime | None = None


class Correction(Form):
    revision: Revision
    actual_minutes: Minutes


class Step(Form):
    title: Title
    initial_estimate_minutes: Minutes | None = None


class Split(Form):
    revision: Revision
    steps: list[Step] = Field(min_length=1, max_length=32)
    confirmed: StrictBool
    revise_balance: StrictBool = False


class StepPatch(Form):
    revision: Revision
    title: Title | None = None
    display_order: StrictInt | None = Field(None, ge=0, le=1000000)
    remaining_estimate_minutes: Minutes | None = None
    completed: StrictBool | None = None
    archived: StrictBool | None = None
    acknowledge: StrictBool = False


class Dependencies(Form):
    revision: Revision
    prerequisites: list[UUID]
