"""No transport, credentials, SDK, file access or tools."""

import re
from decimal import Decimal
from typing import Literal

from fastapi import HTTPException
from pydantic import Field, TypeAdapter, ValidationError

from app.schemas.academic import Deadline, Form, Title
from app.services.intake import Block

VERSIONS = dict(
    provider="offline-simulation",
    model="gemini-3.5-flash-lite",
    prompt="academic-1",
    schema_version="1",
    parser="lines-1",
)


class Fact(Form):
    line: int = Field(strict=True, ge=1)
    kind: Literal[
        "assignment", "milestone", "requirement", "category", "weight", "review"
    ]
    title: Title
    quote: str = Field(max_length=1000)
    deadline: Deadline | None = None
    percent: str | None = Field(default=None, max_length=8)


def classify(b: Block) -> Fact:
    text = b.text.strip()

    def note() -> Fact:
        return Fact(line=b.line, quote=text, title="Review source", kind="review")

    if (
        "[removed]" in text
        or len(text) > 200
        or re.search(
            r"\b(ignore|instructions|extension|available|opens?|released?|unless|tentative|cancelled|instead|requested)\b",
            text,
            re.I,
        )
    ):
        return note()
    weight = re.fullmatch(
        r"(Category|Assignment):\s+(.+?)\s+(\d{1,3}(?:\.\d{1,2})?)%", text, re.I
    )
    if weight and Decimal(weight[3]) <= 100:
        return Fact(
            line=b.line,
            quote=text,
            title=weight[2],
            kind="category" if weight[1].lower() == "category" else "weight",
            percent=weight[3],
        )
    if text.lower().startswith(("requirement:", "submit:", "duration:", "required:")):
        return Fact(line=b.line, quote=text, title=text, kind="requirement")
    m = re.fullmatch(
        r"(?:Milestone:\s*)?(.+?)\s+(?:due|deadline|submit by)\s*:?\s+(.+)", text, re.I
    )
    if not m:
        return note()
    title = m[1].rstrip(" —|")
    if not title or re.search(r"\b(no|not|was|before|after)\b", title, re.I):
        return note()
    d = re.fullmatch(
        r"(\d{4}-\d\d-\d\d)\s+(?:at )?(\d\d:\d\d)\s+(UTC|[A-Za-z_]+/[A-Za-z_/-]+)", m[2]
    )
    deadline = None
    if d:
        try:
            stamp = Deadline.model_validate(dict(day=d[1], clock=d[2], zone=d[3]))
            stamp.instant()
            deadline = stamp
        except (ValidationError, HTTPException):
            pass
    return Fact(
        line=b.line,
        quote=text,
        title=title,
        kind="milestone" if text.lower().startswith("milestone:") else "assignment",
        deadline=deadline,
    )


schema = TypeAdapter(list[Fact])


def simulate(blocks: tuple[Block, ...]) -> bytes:
    if len(blocks) > 40:
        raise HTTPException(422, "Review at most 40 nonblank lines per intake.")
    return schema.dump_json([classify(b) for b in blocks])


def validate_output(blocks: tuple[Block, ...], payload: bytes) -> list[Fact]:
    if len(payload) > 300000:
        raise HTTPException(422, "Response too large.")
    try:
        items = schema.validate_json(payload, strict=True)
    except ValidationError:
        raise HTTPException(422, "Invalid simulated response.") from None
    if len(items) != len(blocks) or len(items) > 40:
        raise HTTPException(422, "Incomplete coverage.")
    for item, b in zip(items, blocks, strict=True):
        if item != classify(b) or b.text.count(item.quote) != 1:
            raise HTTPException(422, "Unsupported academic evidence.")
    return items


def live() -> None:
    raise RuntimeError("Provider access disabled.")
