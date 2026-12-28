import unicodedata
from dataclasses import asdict
from datetime import timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field, StrictBool, StrictInt
from starlette.convertors import StringConvertor, register_url_convertor

from app.api.v1 import academic, steps
from app.api.v1.academic import Key, Store
from app.api.v1.identity import guard
from app.api.v1.schedule import capture
from app.db.academic import assignments
from app.db.intelligence import imports, proposals
from app.integrations import academic_mock as mock
from app.repositories.academic import Row, conflict, fingerprint, now
from app.repositories.intelligence import change, check, draft, relock, save
from app.scheduling.model import Review
from app.schemas.academic import (
    Assignment,
    Deadline,
    Dependencies,
    Form,
    Minutes,
    Patch,
    Revision,
    Split,
    Step,
    Title,
)
from app.services import evidence, intake

router = APIRouter(prefix="/api/v1", dependencies=[Depends(guard)])
Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class Intent(Form):
    course_id: UUID
    assignment_id: UUID | None = None


class Consent(Form):
    digest: Digest
    consent: StrictBool
    lines: list[Revision] = Field(min_length=1, max_length=40)


class Version(Form):
    digest: Digest
    revision: Revision


class Correction(Version):
    reject: StrictBool = False
    title: Title | None = None
    deadline: Deadline | None = None


class Approval(Version):
    selected: list[StrictInt] = Field(default_factory=list, max_length=10)
    revise_balance: StrictBool = False


def slots(repo: Store) -> int:
    try:
        return 100 - len(capture(repo, 1, now()).tasks)
    except Review:
        raise conflict("Review active scheduling limits.") from None


def target(repo: Store, data: Row) -> None:
    academic.check_parent(repo, data)
    if (
        data.get("assignment_id")
        and steps.parent(repo, data["assignment_id"])["course_id"] != data["course_id"]
    ):
        raise conflict()


@router.post("/syllabus-imports", status_code=201)
def begin(repo: Store, key: Key, data: Intent) -> Row:
    body = data.model_dump()
    target(repo, body)
    row = repo.replay(imports, key, body)
    if not row:
        if sum(r["expires_at"] > now() for r in repo.rows(imports)) >= 64:
            raise HTTPException(429, "Daily review capacity reached.")
        row = save(
            repo, imports, key, body, **body, expires_at=now() + timedelta(minutes=30)
        )
    return dict(id=check(row)["id"], bytes=65536, expires=row["expires_at"])


def disclosure(repo: Store, row: Row, blocks: tuple[intake.Block, ...]) -> Row:
    operation = "brief" if row["assignment_id"] else "syllabus"
    request = dict(
        **mock.VERSIONS,
        operation=operation,
        purpose="Identify academic obligations for student review",
        blocks=[asdict(b) for b in blocks],
    )
    digest = fingerprint(
        dict(
            owner=repo.user.id,
            id=row["id"],
            target=row["assignment_id"] or row["course_id"],
            revision=repo.user.planning_revision,
            request=request,
        )
    )
    return dict(
        request=request, digest=digest, slots=slots(repo), expires=row["expires_at"]
    )


@router.put("/syllabus-imports/{id}/content")
async def upload(repo: Store, id: UUID, key: Key, request: Request) -> Row:
    row = check(repo.get(imports, id))
    owner, rev = repo.user.id, repo.user.planning_revision
    repo.db.commit()
    import anyio

    try:
        with anyio.fail_after(10):
            raw = await intake.receive(request)
    except TimeoutError:
        raise HTTPException(408, "Paste timed out. Start again.") from None
    blocks = await anyio.to_thread.run_sync(intake.prepare, raw)
    del raw
    relock(repo, owner, rev)
    row = check(repo.get(imports, id))
    target(repo, row)
    preview = disclosure(repo, row, blocks)
    digest = fingerprint(dict(blocks=preview["request"]["blocks"]))
    if row["upload_key"]:
        if row["upload_key"] != key or row["consent"] != preview["digest"]:
            raise conflict()
        intake.passages(owner, id)
    else:
        if repo.rows(imports, upload_key=key):
            raise conflict()
        change(
            repo,
            imports,
            row,
            source_digest=digest,
            upload_key=key,
            consent=preview["digest"],
        )
        intake.remember(owner, id, blocks, row["expires_at"], now())
    return preview


def norm(value: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum()
    )


def inspect_items(repo: Store, p: Row) -> list[Row]:
    body = p["payload"]
    existing = repo.rows(assignments, course_id=UUID(body["course"]))
    rows = body["items"]
    result = []
    for item in rows:
        name = norm(item["title"])
        candidate = item["kind"] in ("assignment", "milestone")
        issue = None
        match = None
        if not candidate or p["assignment_id"]:
            issue = "Reference only"
        elif not name:
            issue = "Check title"
        elif any(
            other["line"] != item["line"]
            and other["kind"] in ("assignment", "milestone")
            and norm(other["title"]) == name
            for other in rows
        ):
            issue = "Conflicting source rows"
        elif not item["deadline"]:
            issue = "Confirm date, time and zone"
        if candidate:
            for a in existing:
                if norm(a["title"]) == name:
                    match = dict(
                        id=a["id"],
                        title=a["title"],
                        due=a["due_at"] or a["pending_due_date"],
                    )
                    due = (
                        Deadline.model_validate(item["deadline"]).instant()
                        if item["deadline"]
                        else None
                    )
                    issue = (
                        "Conflicting revision"
                        if due and a["due_at"] and due != a["due_at"]
                        else "Likely duplicate"
                    )
                    break
        past = bool(
            item["deadline"]
            and Deadline.model_validate(item["deadline"]).instant() < now()
        )
        result.append(dict(item, issue=issue, existing=match, past=past))
    return result


def view(repo: Store, p: Row) -> Row:
    check(p)
    if p["planning_revision"] != repo.user.planning_revision or not p["payload"]:
        raise conflict("Review is stale or closed. Start again.")
    body = p["payload"]
    result = dict(
        id=p["id"],
        revision=p["revision"],
        operation=p["operation"],
        expires=p["expires_at"],
        digest=fingerprint(
            dict(
                owner=repo.user.id,
                id=p["id"],
                revision=p["revision"],
                planning=p["planning_revision"],
                body=body,
            )
        ),
        slots=slots(repo),
    )
    if p["import_id"]:
        return dict(result, items=inspect_items(repo, p), duplicate=body["duplicate"])
    return dict(result, **body)


def verify(repo: Store, p: Row, data: Version) -> Row:
    current = view(repo, p)
    if data.digest != current["digest"] or data.revision != current["revision"]:
        raise conflict()
    return current


@router.post("/syllabus-imports/{id}/analyze", status_code=201)
def analyze(repo: Store, id: UUID, data: Consent, key: Key) -> Row:
    body = dict(data.model_dump(), id=id)
    prior = repo.replay(proposals, key, body)
    if prior:
        return view(repo, prior)
    row = check(repo.get(imports, id))
    owner, rev = repo.user.id, repo.user.planning_revision
    blocks = intake.passages(owner, id)
    preview = disclosure(repo, row, blocks)
    if (
        not data.consent
        or data.lines != [b.line for b in blocks]
        or data.digest != row["consent"]
        or data.digest != preview["digest"]
    ):
        raise conflict("Preview again before consenting.")
    intake.discard(owner, id)
    repo.db.commit()
    facts = mock.extract(blocks)
    items = [
        dict(
            f.model_dump(mode="json"),
            start=evidence.span(b, f)[0],
            end=evidence.span(b, f)[1],
            evidence=evidence.assess(b, f),
            corrected=False,
        )
        for f, b in zip(facts, blocks, strict=True)
    ]
    relock(repo, owner, rev)
    current = check(repo.get(imports, id))
    if current != row:
        raise conflict()
    duplicate = any(
        r["id"] != id and r["expires_at"] > now()
        for r in repo.rows(
            imports, course_id=row["course_id"], source_digest=row["source_digest"]
        )
    )
    p = draft(
        repo,
        key,
        body,
        preview["request"]["operation"],
        dict(
            course=str(row["course_id"]),
            items=items,
            duplicate=duplicate,
            source=data.digest,
        ),
        import_id=id,
        assignment_id=row["assignment_id"],
    )
    change(repo, imports, row, expires_at=p["expires_at"])
    return view(repo, p)


def by_import(repo: Store, id: UUID) -> Row:
    rows = repo.rows(proposals, import_id=id)
    if not rows:
        raise HTTPException(404, "No review available.")
    return rows[0]


@router.get("/syllabus-imports/{id}")
def status(repo: Store, id: UUID, page: Revision = 1) -> Row:
    result = view(repo, by_import(repo, id))
    items = result["items"]
    return dict(result, total=len(items), items=items[(page - 1) * 10 : page * 10])


@router.patch("/ai-proposals/{id}/items/{line}")
def correct(repo: Store, id: UUID, line: int, data: Correction) -> Row:
    p = repo.get(proposals, id)
    verify(repo, p, data)
    body = p["payload"]
    rows = body.get("items", [])
    item = next((x for x in rows if x["line"] == line), None)
    if not item:
        raise conflict()
    if data.reject:
        rows.remove(item)
    elif (
        item["kind"] in ("assignment", "milestone")
        and data.title
        and data.deadline
        and data.deadline.clock
    ):
        data.deadline.instant()
        item.update(
            title=data.title,
            deadline=data.deadline.model_dump(mode="json"),
            corrected=True,
            evidence="student correction",
        )
    else:
        raise conflict("Provide an explicit deadline and title.")
    if not rows:
        body.pop("source", None)
    return view(repo, change(repo, proposals, p, payload=body))


def close(repo: Store, p: Row) -> None:
    if p["receipts"]:
        change(repo, proposals, p, payload={}, import_id=None)
    else:
        repo.db.execute(proposals.delete().filter_by(user_id=repo.user.id, id=p["id"]))


@router.delete("/syllabus-imports/{id}")
def cancel(repo: Store, id: UUID) -> Response:
    repo.get(imports, id)
    for p in repo.rows(proposals, import_id=id):
        close(repo, p)
    repo.db.execute(imports.delete().filter_by(user_id=repo.user.id, id=id))
    intake.discard(repo.user.id, id)
    return Response(status_code=204)


@router.post("/ai-proposals/{id}/reject")
def reject(repo: Store, id: UUID, data: Version) -> Response:
    p = repo.get(proposals, id)
    verify(repo, p, data)
    if p["import_id"]:
        return cancel(repo, p["import_id"])
    close(repo, p)
    return Response(status_code=204)


@router.post("/syllabus-imports/{id}/confirm")
def confirm_import(repo: Store, id: UUID, data: Approval, key: Key) -> Row:
    return confirm(repo, by_import(repo, id)["id"], data, key)


@router.post("/ai-proposals/{id}/confirm")
def confirm(repo: Store, id: UUID, data: Approval, key: Key) -> Row:
    p = repo.get(proposals, id)
    request = fingerprint(dict(id=id, **data.model_dump()))
    for prior in repo.rows(proposals):
        receipt = prior["receipts"].get(str(key))
        if receipt:
            if request != receipt["request"]:
                raise conflict()
            return dict(records=receipt["records"], replayed=True)
    current = verify(repo, p, data)
    body = p["payload"]
    if not p["import_id"]:
        records = apply_steps(repo, p, data)
        remaining = False
    else:
        selected = [i for i in current["items"] if i["line"] in data.selected]
        if (
            not selected
            or len(selected) != len(data.selected)
            or len(selected) > current["slots"]
            or any(i["issue"] for i in selected)
        ):
            raise conflict("Review selection, duplicates and the 100-task limit.")
        records = []
        for item in selected:
            record = academic.create(
                repo,
                "assignments",
                uuid4(),
                Assignment(
                    course_id=UUID(body["course"]),
                    title=item["title"],
                    deadline=Deadline.model_validate(item["deadline"]),
                ),
            )
            records.append(
                dict(
                    id=str(record["id"]),
                    origin="correction" if item["corrected"] else "extracted",
                )
            )
        body["items"] = [i for i in body["items"] if i["line"] not in data.selected]
        remaining = bool(body["items"])
    receipts = dict(p["receipts"])
    receipts[str(key)] = dict(request=request, records=records, digest=data.digest)
    updated = change(
        repo,
        proposals,
        p,
        payload=body if remaining else {},
        receipts=receipts,
        planning_revision=repo.user.planning_revision,
    )
    return dict(records=records, remaining=view(repo, updated) if remaining else None)


class Assist(Form):
    revision: Revision
    title: Title
    consent: StrictBool
    model: str
    prompt: str


class Suggestion(Form):
    key: Revision
    title: Title
    minutes: Minutes | None
    after: list[Revision] = Field(max_length=11)


class Changes(Version):
    suggestions: list[Suggestion] = Field(min_length=1, max_length=12)


def eligible(repo: Store, id: UUID) -> Row:
    a = steps.parent(repo, id)
    if a["estimate_mode"] != "whole":
        raise conflict("Edit existing steps manually.")
    return academic.detail(repo, "assignments", id)


def summary(
    repo: Store, a: Row, op: str, rows: list[Suggestion], corrected: bool
) -> Row:
    seen: set[int] = set()
    for s in rows:
        if (
            s.key > 12
            or s.key in seen
            or not set(s.after) <= seen
            or len(set(s.after)) != len(s.after)
        ):
            raise conflict("Use unique keys and only earlier prerequisites.")
        seen.add(s.key)
    if op == "estimate" and (len(rows) != 1 or not rows[0].minutes):
        raise conflict("Supply one remaining estimate.")
    total = sum(s.minutes or 0 for s in rows)
    unknown = sum(s.minutes is None for s in rows)
    previous = None if a["unknown_count"] else a["known_minutes"]
    return dict(
        suggestions=[s.model_dump() for s in rows],
        previous=previous,
        total=total,
        unknown=unknown,
        delta=None if previous is None or unknown else total - previous,
        corrected=corrected,
        revision_at_start=a["revision"],
        projected=100 - slots(repo) + len(rows) - 1,
        versions=mock.VERSIONS,
    )


class Operation(StringConvertor):
    regex = "estimate|decomposition"


register_url_convertor("assist", Operation())


@router.post("/assignments/{id}/{operation:assist}", status_code=201)
def assist(repo: Store, id: UUID, operation: str, data: Assist, key: Key) -> Row:
    a = eligible(repo, id)
    request = dict(
        owner=repo.user.id,
        id=id,
        operation=operation,
        versions=mock.VERSIONS,
        **data.model_dump(),
    )
    if (
        not data.consent
        or a["title"] != data.title
        or a["revision"] != data.revision
        or data.model != mock.VERSIONS["model"]
        or data.prompt != mock.VERSIONS["prompt"]
    ):
        raise conflict()
    prior = repo.replay(proposals, key, request)
    if prior:
        return view(repo, prior)
    if sum(r["expires_at"] > now() for r in repo.rows(proposals)) >= 64:
        raise HTTPException(429, "Finish another review.")
    owner, revision = repo.user.id, repo.user.planning_revision
    repo.db.commit()
    rows = [Suggestion.model_validate(s) for s in mock.suggestions(operation)]
    relock(repo, owner, revision)
    if not 1 <= len(rows) <= 12:
        raise conflict()
    payload = summary(repo, eligible(repo, id), operation, rows, False)
    return view(repo, draft(repo, key, request, operation, payload, assignment_id=id))


@router.patch("/ai-proposals/{id}/steps")
def revise(repo: Store, id: UUID, data: Changes) -> Row:
    p = repo.get(proposals, id)
    verify(repo, p, data)
    if p["import_id"]:
        raise conflict()
    updated = summary(
        repo, eligible(repo, p["assignment_id"]), p["operation"], data.suggestions, True
    )
    return view(repo, change(repo, proposals, p, payload=updated))


def apply_steps(repo: Store, p: Row, data: Approval) -> list[Row]:
    id = p["assignment_id"]
    a = eligible(repo, id)
    body = p["payload"]
    rows = [Suggestion.model_validate(s) for s in body["suggestions"]]
    if (
        data.selected
        or body["projected"] > 100
        or a["revision"] != body["revision_at_start"]
    ):
        raise conflict()
    if body["delta"] != 0 and not data.revise_balance:
        raise conflict("Confirm the revised balance.")
    if p["operation"] == "estimate":
        academic.edit(
            repo,
            "assignments",
            id,
            Patch.model_validate(
                dict(revision=a["revision"], remaining_estimate_minutes=rows[0].minutes)
            ),
        )
        ids = [id]
    else:
        saved = steps.split(
            repo,
            id,
            Split(
                revision=a["revision"],
                confirmed=True,
                revise_balance=data.revise_balance,
                steps=[
                    Step(title=s.title, initial_estimate_minutes=s.minutes)
                    for s in rows
                ],
            ),
            uuid4(),
        )
        mapping = {s.key: r["id"] for s, r in zip(rows, saved, strict=True)}
        for s in rows:
            if s.after:
                steps.replace(
                    repo,
                    mapping[s.key],
                    Dependencies(
                        revision=1, prerequisites=[mapping[k] for k in s.after]
                    ),
                )
        ids = list(mapping.values())
    return [
        dict(id=str(k), origin="correction" if body["corrected"] else "suggestion")
        for k in ids
    ]
