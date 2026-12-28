"""Resolve source claims without calling the scripted generator."""

import re
from datetime import time
from decimal import Decimal
from typing import Literal

from fastapi import HTTPException
from pydantic import Field, TypeAdapter, ValidationError

from app.schemas.academic import Deadline, Form, Title
from app.services.intake import Block


class Fact(Form):
    line: int = Field(strict=True, ge=1)
    kind: Literal[
        "assignment", "milestone", "requirement", "category", "weight", "review"
    ]
    title: Title
    quote: str = Field(max_length=1000)
    deadline: Deadline | None = None
    percent: str | None = Field(default=None, max_length=8)


schema = TypeAdapter(list[Fact])
Status = Literal["supported", "equivalent", "uncertain"]


def require(condition: bool) -> None:
    if not condition:
        raise HTTPException(422, "Unsupported academic evidence.")


def span(b: Block, f: Fact) -> tuple[int, int]:
    require(b.line == f.line and f.quote == b.text.strip() and bool(f.quote))
    require(b.text.count(f.quote) == 1 and b.end - b.start == len(b.text))
    start = b.start + b.text.index(f.quote)
    return start, start + len(f.quote)


def normalize(s: str) -> str:
    return " ".join(s.split())


def date_support(value: str, d: Deadline) -> Status:
    match = re.fullmatch(
        r"(\d{4}-\d{2}-\d{2})\s+(?:at )?(\d{1,2}):(\d{2})(?: ([AP]M))?\s+(\S+)", value
    )
    if not match:
        raise HTTPException(422, "Unresolved source date.")
    day, hour, minute, meridian, zone = match.groups()
    h = int(hour)
    if meridian:
        require(1 <= h <= 12)
        h = h % 12 + (12 if meridian == "PM" else 0)
    require(h < 24 and int(minute) < 60)
    require(
        d.day.isoformat() == day
        and d.clock == time(h, int(minute))
        and d.zone == zone
        and d.fold is None
    )
    d.instant()
    return "equivalent" if meridian else "supported"


def assess(b: Block, f: Fact) -> Status:
    span(b, f)
    text = f.quote
    if f.kind == "review":
        require(f.title == "Review source" and f.deadline is None and f.percent is None)
        return "uncertain"
    require(len(text) <= 200 and "[removed]" not in text)
    require(
        not re.search(
            r"\b(ignore|instructions|extension|available|opens?|released?|unless|tentative|cancelled|instead|requested)\b",
            text,
            re.I,
        )
    )
    if f.kind == "requirement":
        require(
            text.lower().startswith(
                ("requirement:", "required:", "duration:", "submit:")
            )
        )
        require(f.title == text and f.deadline is None and f.percent is None)
        return "supported"
    if f.kind in ("category", "weight"):
        prefix, sep, rest = text.partition(":")
        require(
            bool(sep)
            and prefix.lower() == ("category" if f.kind == "category" else "assignment")
        )
        fields = rest.split()
        require(len(fields) >= 2 and " ".join(fields[:-1]) == normalize(f.title))
        source = fields[-1]
        require(bool(re.fullmatch(r"\d{1,3}(?:\.\d{1,2})?%", source)))
        value = f.percent or ""
        require(bool(re.fullmatch(r"\d{1,3}(?:\.\d{1,2})?", value)))
        require(f.deadline is None and Decimal(value) == Decimal(source[:-1]) <= 100)
        return "supported" if source[:-1] == value else "equivalent"
    require(f.percent is None)
    milestone = text.casefold().startswith("milestone:")
    require(milestone == (f.kind == "milestone"))
    rest = text.split(":", 1)[1].strip() if milestone else text
    require(
        not rest.lower().startswith(
            (
                "duration:",
                "requirement:",
                "required:",
                "submit:",
                "assignment:",
                "category:",
            )
        )
    )
    parts = re.split(r"\s+(?:due|deadline|submit by)\s*:?\s+", rest, flags=re.I)
    require(len(parts) == 2)
    name = parts[0].rstrip(" —|")
    require(normalize(name) == normalize(f.title))
    require(
        not re.search(
            r"\b(no|not|was|before|after|optional|proposed|"
            r"possible|might|if|extended|may be)\b",
            name,
            re.I,
        )
    )
    if f.deadline is None:
        return "uncertain"
    status = date_support(parts[1], f.deadline)
    return "equivalent" if name != f.title else status


def validate_output(blocks: tuple[Block, ...], payload: bytes) -> list[Fact]:
    if len(payload) > 300000:
        raise HTTPException(422, "Response too large.")
    try:
        items = schema.validate_json(payload, strict=True)
    except ValidationError:
        raise HTTPException(422, "Invalid simulated response.") from None
    if len(items) != len(blocks) or not 1 <= len(items) <= 40:
        raise HTTPException(422, "Incomplete coverage.")
    for f, b in zip(items, blocks, strict=True):
        assess(b, f)
    return items
