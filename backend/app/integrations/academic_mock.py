"""No transport, credentials, SDK, file access or tools."""

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import HTTPException
from pydantic import ValidationError

from app.schemas.academic import Deadline
from app.services.evidence import Fact as Fact
from app.services.evidence import schema
from app.services.evidence import validate_output as validate_output
from app.services.intake import Block

VERSIONS = dict(
    provider="offline-simulation",
    model="gemini-3.5-flash-lite",
    prompt="academic-1",
    schema_version="1",
    parser="lines-1",
    evidence="fields-2",
)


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
    if text.lower().startswith(("assignment:", "category:")) or re.search(
        r"\b(optional|proposed|possible|might|if|extended|may be)\b", text, re.I
    ):
        return note()
    if not m:
        return note()
    title = m[1].rstrip(" —|")
    if not title or re.search(r"\b(no|not|was|before|after)\b", title, re.I):
        return note()
    d = re.fullmatch(
        r"(\d{4}-\d\d-\d\d)\s+(?:at )?(\d\d:\d\d)\s+(UTC|[A-Za-z_]+/[A-Za-z_/-]+)", m[2]
    )
    clock12 = re.fullmatch(
        r"(\d{4}-\d\d-\d\d) (\d{1,2}:\d\d [AP]M) (UTC|[A-Za-z_]+/[A-Za-z_/-]+)", m[2]
    )
    deadline = None
    if clock12:
        try:
            local = datetime.strptime(clock12[2], "%I:%M %p").time()
            stamp = Deadline.model_validate(
                dict(day=clock12[1], clock=local, zone=clock12[3])
            )
            stamp.instant()
            deadline = stamp
        except (ValueError, HTTPException):
            pass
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


def simulate(blocks: tuple[Block, ...]) -> bytes:
    if len(blocks) > 40:
        raise HTTPException(422, "Review at most 40 nonblank lines per intake.")
    return schema.dump_json([classify(b) for b in blocks])


def live() -> None:
    raise RuntimeError("Provider access disabled.")


def suggestions(operation: str) -> list[dict[str, object]]:
    if operation == "estimate":
        return [dict(key=1, title="Remaining effort", minutes=90, after=[])]
    return [
        dict(key=i, title=title, minutes=minutes, after=[])
        for i, (title, minutes) in enumerate(
            [
                ("Outline requirements and list deliverables", 15),
                ("Prepare a first draft for review", 60),
                ("Check the draft against each requirement", 15),
            ],
            1,
        )
    ]


def extract(
    blocks: tuple[Block, ...],
    failure: Literal["safety", "rate", "timeout"] | None = None,
) -> list[Fact]:
    # Exactly one local attempt. No network fallback or retry on unknown outcomes.
    if failure:
        raise HTTPException(
            {"safety": 422, "rate": 429, "timeout": 504}[failure],
            "Simulation unavailable. Use manual entry.",
        )
    try:
        return validate_output(blocks, simulate(blocks))
    except (ValidationError, TimeoutError):
        raise HTTPException(422, "Simulation incomplete. Review manually.") from None
