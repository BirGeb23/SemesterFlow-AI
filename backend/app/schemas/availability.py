from datetime import date, time
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from pydantic import Field, StrictBool, StrictInt

from app.repositories.academic import Row
from app.schemas.academic import Deadline, Form, Revision


class Rule(Form):
    id: UUID | None = None
    weekday: StrictInt = Field(ge=0, le=6)
    kind: Literal["available", "sleep", "break", "essential"]
    local_start: time
    local_end: time
    ends_next_day: StrictBool
    zone: str = Field(max_length=64)
    effective_from: date
    effective_until: date | None = None

    def fields(self) -> Row:
        try:
            ZoneInfo(self.zone)
        except (ValueError, ZoneInfoNotFoundError):
            raise HTTPException(422, "Unknown time zone.") from None
        if (
            self.local_start.tzinfo
            or self.local_end.tzinfo
            or self.local_end == self.local_start
            or (self.local_end < self.local_start) != self.ends_next_day
            or (self.effective_until and self.effective_until < self.effective_from)
        ):
            raise HTTPException(422, "Check the dates, times and overnight option.")
        return self.model_dump(exclude={"id"})


class Week(Form):
    revision: StrictInt = Field(ge=0)
    rules: list[Rule] = Field(max_length=128)


class Event(Form):
    kind: Literal["essential", "break", "unavailable"]
    start: Deadline
    end: Deadline

    def fields(self) -> Row:
        start, end = self.start.instant(), self.end.instant()
        if start >= end or self.start.zone != self.end.zone:
            raise HTTPException(422, "Choose a later end in the same time zone.")
        return dict(kind=self.kind, starts_at=start, ends_at=end, zone=self.start.zone)


class EventEdit(Event):
    revision: Revision
