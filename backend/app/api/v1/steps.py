from graphlib import CycleError, TopologicalSorter
from uuid import UUID, uuid5

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.v1.academic import Key, Store, check_parent
from app.api.v1.identity import guard
from app.db.academic import assignments, subtasks, work_logs
from app.repositories.academic import Row, conflict, now
from app.schemas.academic import Dependencies, Removal, Split, StepPatch
from app.services.progress import transition, views

router = APIRouter(prefix="/api/v1", dependencies=[Depends(guard)])


def parent(repo: Store, id: UUID) -> Row:
    row = repo.get(assignments, id, True)
    check_parent(repo, row)
    if row["completed_at"]:
        raise conflict("Reopen the assignment before changing subtasks.")
    return row


def bump(repo: Store, a: Row) -> None:
    repo.update(assignments, a, a["revision"], {}, force=True)


@router.get("/assignments/{id}/subtasks")
def listing(repo: Store, id: UUID) -> list[Row]:
    return list(views(repo, [repo.get(assignments, id)])[0]["subtasks"])


@router.get("/subtasks/{id}")
def detail(repo: Store, id: UUID) -> Row:
    step = repo.get(subtasks, id)
    return next(s for s in listing(repo, step["assignment_id"]) if s["id"] == id)


@router.post("/assignments/{id}/subtasks", status_code=201)
def split(repo: Store, id: UUID, data: Split, key: Key) -> list[Row]:
    a = parent(repo, id)
    payload = dict(data.model_dump(), assignment_id=id)
    if repo.replay(subtasks, key, payload):
        return listing(repo, id)
    if not data.confirmed:
        raise conflict("Confirm the proposed steps.")
    view = views(repo, [a])[0]
    if a["estimate_mode"] == "whole":
        estimates = [s.initial_estimate_minutes for s in data.steps]
        if (
            view["unknown_count"]
            or None in estimates
            or sum(v for v in estimates if v is not None) != view["known_minutes"]
        ) and not data.revise_balance:
            raise conflict("Confirm the revised balance.")
    repo.update(assignments, a, data.revision, dict(estimate_mode="steps"), force=True)
    order = max((s["display_order"] for s in view["subtasks"]), default=0)
    for i, step in enumerate(data.steps):
        repo.insert(
            subtasks,
            key if not i else uuid5(key, str(i)),
            payload,
            dict(step.model_dump(), assignment_id=id, display_order=order + i + 1),
        )
    return listing(repo, id)


def linked(repo: Store, s: Row) -> bool:
    graph = repo.dependencies(s["assignment_id"])
    return s["id"] in graph or any(s["id"] in v for v in graph.values())


@router.patch("/subtasks/{id}")
def edit(repo: Store, id: UUID, data: StepPatch) -> Row:
    s = repo.get(subtasks, id)
    a = parent(repo, s["assignment_id"])
    values = data.model_dump(exclude_unset=True, exclude={"revision", "acknowledge"})
    if not values or None in values.values():
        raise HTTPException(422, "Check step values.")
    if s["archived_at"] and values != {"archived": False}:
        raise conflict("Restore this step first.")
    if "archived" in values:
        if len(values) != 1 or linked(repo, s):
            raise conflict("Remove prerequisites and archive separately.")
        if data.archived and not s["completed_at"] and not data.acknowledge:
            raise conflict("Confirm removal of unfinished workload.")
        values["archived_at"] = now() if values.pop("archived") else None
    transition(s, values, repo.rows(work_logs, subtask_id=id))
    if repo.update(subtasks, s, data.revision, values)["revision"] != s["revision"]:
        bump(repo, a)
    return detail(repo, id)


@router.put("/subtasks/{id}/dependencies")
def replace(repo: Store, id: UUID, data: Dependencies) -> Row:
    s = repo.get(subtasks, id, True)
    a = parent(repo, s["assignment_id"])
    graph = repo.dependencies(a["id"])
    ids = set(data.prerequisites)
    if len(ids) != len(data.prerequisites) or id in ids:
        raise conflict("Remove duplicate or self prerequisites.")
    allowed = {
        r["id"]
        for r in repo.rows(subtasks, assignment_id=a["id"])
        if not r["archived_at"]
    }
    if not ids <= allowed:
        raise HTTPException(404, "Prerequisite unavailable.")
    changed = graph.get(id, set()) != ids
    graph[id] = ids
    try:
        TopologicalSorter(graph).prepare()
    except CycleError:
        raise conflict("Prerequisites would create a cycle.") from None
    repo.update(subtasks, s, data.revision, {}, force=changed)
    if changed:
        repo.replace(s, ids)
        bump(repo, a)
    return detail(repo, id)


@router.delete("/subtasks/{id}", status_code=204)
def remove(repo: Store, id: UUID, data: Removal) -> Response:
    s = repo.get(subtasks, id)
    a = parent(repo, s["assignment_id"])
    if (
        linked(repo, s)
        or repo.rows(work_logs, subtask_id=id)
        or s["completed_at"]
        or s["remaining_estimate_minutes"]
    ):
        raise conflict("Archive steps with history or dependencies.")
    from app.repositories.schedule import referenced

    if referenced(repo, id):
        raise conflict("Schedule history references this work. Archive it instead.")
    repo.delete(subtasks, s, data.revision)
    bump(repo, a)
    return Response(status_code=204)
