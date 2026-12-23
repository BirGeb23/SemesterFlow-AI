from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import AwareDatetime
from starlette.convertors import StringConvertor, register_url_convertor

from app.api.v1.identity import DB, Principal, guard
from app.db.academic import assignments, courses, terms
from app.repositories.academic import Records, Row, conflict, now, public
from app.schemas.academic import Assignment, Course, Patch, Removal, Term, normalize


class ResourceKind(StringConvertor):
    regex = "terms|courses|assignments"


register_url_convertor("academic", ResourceKind())
router = APIRouter(prefix="/api/v1", dependencies=[Depends(guard)])


def records(db: DB, principal: Principal) -> Records:
    return Records(db, principal[0])


Store = Annotated[Records, Depends(records, scope="function")]
Key = Annotated[UUID, Header(alias="Idempotency-Key")]
Kind = Literal["terms", "courses", "assignments"]
tables = {"terms": terms, "courses": courses, "assignments": assignments}
fields = {
    "terms": {"starts_on", "ends_on"},
    "courses": {"code"},
    "assignments": {"priority", "deadline"},
}


def check_parent(repo: Records, row: Row) -> None:
    if "course_id" in row:
        row = repo.get(courses, row["course_id"], True)
    if "term_id" in row:
        repo.get(terms, row["term_id"], True)


def create(
    repo: Records, kind: Kind, key: UUID, form: Term | Course | Assignment
) -> Row:
    data = form.model_dump()
    check_parent(repo, data)
    t = tables[kind]
    existing = repo.replay(t, key, data)
    return public(existing or repo.insert(t, key, data, normalize(data.copy())))


@router.post("/terms", status_code=201)
def create_term(repo: Store, key: Key, data: Term) -> Row:
    return create(repo, "terms", key, data)


@router.post("/courses", status_code=201)
def create_course(repo: Store, key: Key, data: Course) -> Row:
    return create(repo, "courses", key, data)


@router.post("/assignments", status_code=201)
def create_assignment(repo: Store, key: Key, data: Assignment) -> Row:
    return create(repo, "assignments", key, data)


@router.get("/{kind:academic}")
def listing(
    repo: Store,
    kind: Kind,
    term_id: UUID | None = None,
    course_id: UUID | None = None,
    state: Literal["open", "completed", "archived"] | None = None,
    due_from: AwareDatetime | None = None,
    due_to: AwareDatetime | None = None,
) -> list[Row]:
    filters = {}
    for name, id, parent, allowed in [
        ("term_id", term_id, terms, "courses"),
        ("course_id", course_id, courses, "assignments"),
    ]:
        if id is not None:
            if kind != allowed:
                raise HTTPException(422, "Invalid filter.")
            repo.get(parent, id)
            filters[name] = id
    rows = repo.rows(tables[kind], **filters)
    if state or due_from or due_to:
        if kind != "assignments" or (due_from and due_to and due_to < due_from):
            raise HTTPException(422, "Invalid assignment filters.")
        rows = [
            r
            for r in rows
            if (
                not state
                or state
                == (
                    "archived"
                    if r["archived_at"]
                    else "completed"
                    if r["completed_at"]
                    else "open"
                )
            )
            and (not due_from or (r["due_at"] and r["due_at"] >= due_from))
            and (not due_to or (r["due_at"] and r["due_at"] <= due_to))
        ]
    return [public(row) for row in rows]


@router.get("/{kind:academic}/{id}")
def detail(repo: Store, kind: Kind, id: UUID) -> Row:
    return public(repo.get(tables[kind], id))


@router.patch("/{kind:academic}/{id}")
def edit(repo: Store, kind: Kind, id: UUID, data: Patch) -> Row:
    row = repo.get(tables[kind], id)
    check_parent(repo, row)
    values = data.model_dump(exclude_unset=True, exclude={"revision"})
    if (
        not values
        or values.keys() - (fields[kind] | {"title", "archived"})
        or any(v is None and k not in ("code", "deadline") for k, v in values.items())
    ):
        raise HTTPException(422, "Invalid fields for this record.")
    if row["archived_at"] and values != {"archived": False}:
        raise conflict("Restore this record first.")
    if "archived" in values:
        values["archived_at"] = now() if values.pop("archived") else None
    if kind == "terms":
        for field in ("starts_on", "ends_on"):
            values.setdefault(field, row[field])
    return public(repo.update(tables[kind], row, data.revision, normalize(values)))


@router.delete("/{kind:academic}/{id}", status_code=204)
def remove(repo: Store, kind: Kind, id: UUID, data: Removal) -> Response:
    row = repo.get(tables[kind], id)
    check_parent(repo, row)
    if (
        (kind == "terms" and repo.rows(courses, term_id=id))
        or (kind == "courses" and repo.rows(assignments, course_id=id))
        or row.get("completed_at")
    ):
        raise conflict("This record has history or dependents. Archive it instead.")
    repo.delete(tables[kind], row, data.revision)
    return Response(status_code=204)
