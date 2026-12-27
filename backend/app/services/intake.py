"""Bounded local passage preparation. No file or URL operations."""

import re
from dataclasses import dataclass
from datetime import datetime
from threading import Lock, Timer
from unicodedata import category, normalize
from uuid import UUID

from fastapi import HTTPException, Request

from app.repositories.academic import conflict

ROUTE = re.compile(
    r"/api/v1/syllabus-imports/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}/content"
)
MASK = re.compile(
    r"\S+@\S+|https?://\S+|\b\d{7,}\b|"
    r"(?:student id|phone|accommodation|password|api key)\b.*",
    re.I,
)


@dataclass(frozen=True)
class Block:
    line: int
    start: int
    end: int
    text: str


def prepare(raw: bytes) -> tuple[Block, ...]:
    try:
        text = normalize(
            "NFC", raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        )
    except UnicodeError:
        raise HTTPException(422, "Supply valid UTF-8 text.") from None
    if len(text) > 60000:
        raise HTTPException(413, "Use at most 60,000 characters.")
    if (
        not text.strip()
        or "%PDF-" in text
        or any(category(c) in {"Cc", "Cf"} and c not in "\n\t" for c in text)
    ):
        raise HTTPException(422, "Use plain, visible text only.")
    blocks = []
    offset = 0
    for i, line in enumerate(text.split("\n"), 1):
        if len(line) > 1000:
            raise HTTPException(413, "Line exceeds 1,000 characters.")
        clean = MASK.sub("[removed]", line)
        if clean.strip():
            blocks.append(Block(i, offset, offset + len(clean), clean))
        offset += len(clean) + 1
    if len(blocks) > 500 or any(len(b.text) > 1000 for b in blocks):
        raise HTTPException(413, "Use up to 500 lines of at most 1,000 characters.")
    return tuple(blocks)


async def receive(request: Request) -> bytes:
    if request.headers.get("content-type", "").lower().replace(" ", "") not in (
        "text/plain",
        "text/plain;charset=utf-8",
    ):
        raise HTTPException(
            415, "Only pasted UTF-8 text is enabled. PDF intake is disabled."
        )
    size = int(request.headers["content-length"])
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > min(size, 65536):
            raise HTTPException(413, "Text exceeds declared length.")
        body.extend(chunk)
    if len(body) != size:
        raise HTTPException(400, "Content length mismatch.")
    return bytes(body)


# A single local process owns short-lived disclosures. No originals on disk.
_lock = Lock()
_slots: dict[tuple[UUID, UUID], tuple[tuple[Block, ...], Timer]] = {}


def discard(owner: UUID, id: UUID | None = None) -> None:
    with _lock:
        for k in list(_slots):
            if k[0] == owner and (id is None or k[1] == id):
                _slots.pop(k)[1].cancel()


def remember(
    owner: UUID, id: UUID, blocks: tuple[Block, ...], until: datetime, now: datetime
) -> None:
    key = (owner, id)
    with _lock:
        if len(_slots) >= 32:
            raise HTTPException(429, "Finish another review first.")
        timer = Timer(max(0, (until - now).total_seconds()), discard, args=key)
        timer.daemon = True
        _slots[key] = (blocks, timer)
        timer.start()


def passages(owner: UUID, id: UUID) -> tuple[Block, ...]:
    with _lock:
        if (owner, id) not in _slots:
            raise conflict("Source expired. Paste again.")
        return _slots[owner, id][0]
