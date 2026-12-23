from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import AwareDatetime
from starlette.convertors import StringConvertor, register_url_convertor

from app.api.v1.identity import DB, Principal, guard
from app.db.academic import assignments, courses, subtasks, terms, work_logs
from app.repositories.academic import Records, Row, conflict, now, public
from app.schemas.academic import (
    Assignment,
    Correction,
    Course,
    Log,
    Patch,
    Removal,
    Term,
    normalize,
)
from app.services.progress import transition, views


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
    "assignments": {"priority", "deadline", "remaining_estimate_minutes", "completed"},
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
    row = existing or repo.insert(t, key, data, normalize(data.copy()))
    return views(repo, [row])[0] if kind == "assignments" else public(row)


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
    return views(repo, rows) if kind == "assignments" else [public(row) for row in rows]


@router.get("/{kind:academic}/{id}")
def detail(repo: Store, kind: Kind, id: UUID) -> Row:
    row = repo.get(tables[kind], id)
    return views(repo, [row])[0] if kind == "assignments" else public(row)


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
    if "archived" in values and len(values) != 1:
        raise conflict("Archive separately.")
    if kind == "assignments":
        if row["estimate_mode"] == "steps":
            if "remaining_estimate_minutes" in values:
                raise conflict("Revise individual subtasks.")
            if "completed" in values:
                if values["completed"] == bool(row["completed_at"]):
                    raise conflict("Already in that state.")
                if values["completed"] and any(
                    not s["archived_at"] and not s["completed_at"]
                    for s in repo.rows(subtasks, assignment_id=id)
                ):
                    raise conflict("Finish or archive unfinished steps first.")
                values["completed_at"] = now() if values.pop("completed") else None
        else:
            transition(row, values, repo.rows(work_logs, assignment_id=id))
    if "archived" in values:
        values["archived_at"] = now() if values.pop("archived") else None
    if kind == "terms":
        for field in ("starts_on", "ends_on"):
            values.setdefault(field, row[field])
    result = repo.update(tables[kind], row, data.revision, normalize(values))
    return views(repo, [result])[0] if kind == "assignments" else public(result)


@router.delete("/{kind:academic}/{id}", status_code=204)
def remove(repo: Store, kind: Kind, id: UUID, data: Removal) -> Response:
    row = repo.get(tables[kind], id)
    check_parent(repo, row)
    if (
        (kind == "terms" and repo.rows(courses, term_id=id))
        or (kind == "courses" and repo.rows(assignments, course_id=id))
        or (
            kind == "assignments"
            and (
                repo.rows(work_logs, assignment_id=id)
                or row["remaining_estimate_minutes"]
            )
        )
        or row.get("estimate_mode") == "steps"
        or row.get("completed_at")
    ):
        raise conflict("This record has history or dependents. Archive it instead.")
    from app.repositories.schedule import referenced

    if referenced(repo, id):
        raise conflict("Schedule history references this work. Archive it instead.")
    repo.delete(tables[kind], row, data.revision)
    return Response(status_code=204)


@router.get("/assignments/{id}/work-logs")
def logs(repo: Store, id: UUID) -> list[Row]:
    repo.get(assignments, id)
    return [public(log) for log in repo.rows(work_logs, assignment_id=id)]


@router.post("/assignments/{id}/work-logs", status_code=201)
def record_log(repo: Store, id: UUID, data: Log, key: Key) -> Row:
    row = repo.get(assignments, id)
    payload = dict(data.model_dump(), assignment_id=id)
    prior = repo.replay(work_logs, key, payload)
    if prior:
        return public(prior)
    check_parent(repo, row)
    if row["completed_at"] or row["archived_at"]:
        raise conflict("Restore and reopen work before logging.")
    if data.worked_at and data.worked_at > now():
        raise conflict("Only confirmed past work can be logged.")
    if data.subtask_id:
        step = repo.get(subtasks, data.subtask_id, True)
        if step["assignment_id"] != id or step["completed_at"]:
            raise conflict("Select an open subtask for this assignment.")
        repo.update(subtasks, step, step["revision"], {}, force=True)
    elif row["estimate_mode"] == "steps":
        raise conflict("Select a subtask.")
    repo.update(assignments, row, data.revision, {}, force=True)
    return public(
        repo.insert(
            work_logs,
            key,
            payload,
            dict(
                assignment_id=id,
                actual_minutes=data.actual_minutes,
                subtask_id=data.subtask_id,
                worked_at=data.worked_at or now(),
            ),
        )
    )


@router.patch("/work-logs/{id}")
def correct_log(repo: Store, id: UUID, data: Correction) -> Row:
    log = repo.get(work_logs, id)
    row = repo.get(assignments, log["assignment_id"], True)
    check_parent(repo, row)
    result = repo.update(
        work_logs, log, data.revision, dict(actual_minutes=data.actual_minutes)
    )
    diff = data.actual_minutes - log["actual_minutes"]
    if diff:
        values = {}
        if log["subtask_id"]:
            step = repo.get(subtasks, log["subtask_id"], True)
            if log["sequence"] <= (step["baseline_sequence"] or 0):
                values["baseline_actual_minutes"] = (
                    step["baseline_actual_minutes"] + diff
                )
            repo.update(subtasks, step, step["revision"], values, force=True)
            values = {}
        elif log["sequence"] <= (row["baseline_sequence"] or 0):
            values["baseline_actual_minutes"] = row["baseline_actual_minutes"] + diff
        repo.update(assignments, row, row["revision"], values, force=True)
    return public(result)
