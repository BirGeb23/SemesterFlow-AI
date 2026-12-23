from uuid import UUID, uuid5

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.v1.academic import Key, Store
from app.api.v1.identity import guard
from app.db.academic import commitments, rules
from app.repositories.academic import Row, conflict, public
from app.schemas.academic import Removal
from app.schemas.availability import Event, EventEdit, Week
from app.services.overlap import warnings

router = APIRouter(prefix="/api/v1", dependencies=[Depends(guard)])


@router.get("/availability")
def week(repo: Store) -> Row:
    rows = repo.rows(rules)
    return dict(
        revision=repo.user.planning_revision,
        rules=[public(r) for r in rows],
        warnings=warnings(rows, repo.rows(commitments)),
    )


@router.put("/availability")
def save_week(repo: Store, data: Week, key: Key) -> Row:
    if repo.user.planning_revision != data.revision:
        raise conflict()
    existing = {r["id"]: r for r in repo.rows(rules)}
    for index, rule in enumerate(data.rules):
        values = rule.fields()
        if rule.id:
            row = existing.pop(rule.id, None)
            if not row:
                raise HTTPException(404, "Rule unavailable.")
            repo.update(rules, row, row["revision"], values)
        else:
            creation = uuid5(key, str(index))
            if repo.replay(rules, creation, values):
                raise conflict()
            repo.insert(rules, creation, values, values)
    for row in existing.values():
        repo.delete(rules, row, row["revision"])
    return week(repo)


@router.get("/commitments")
def events(repo: Store) -> list[Row]:
    return [public(r) for r in repo.rows(commitments)]


@router.get("/commitments/{id}")
def event(repo: Store, id: UUID) -> Row:
    return public(repo.get(commitments, id))


@router.post("/commitments", status_code=201)
def create(repo: Store, data: Event, key: Key) -> Row:
    payload = data.model_dump()
    return public(
        repo.replay(commitments, key, payload)
        or repo.insert(commitments, key, payload, data.fields())
    )


@router.patch("/commitments/{id}")
def edit(repo: Store, id: UUID, data: EventEdit) -> Row:
    return public(
        repo.update(
            commitments, repo.get(commitments, id), data.revision, data.fields()
        )
    )


@router.delete("/commitments/{id}", status_code=204)
def remove(repo: Store, id: UUID, data: Removal) -> Response:
    repo.delete(commitments, repo.get(commitments, id), data.revision)
    return Response(status_code=204)


@router.get("/workspace")
def workspace(repo: Store) -> Row:
    """Read one owner's snapshot under the principal lock, including preferences."""
    from app.db.academic import assignments, courses, terms
    from app.repositories.identity import owned_preferences
    from app.services.progress import views

    prefs = owned_preferences(repo.db, repo.user)
    return dict(
        me=dict(
            id=repo.user.id,
            timezone=repo.user.timezone,
            daily_limit_minutes=prefs.daily_limit_minutes,
            break_minutes=prefs.break_minutes,
        ),
        terms=[public(t) for t in repo.rows(terms)],
        courses=[public(c) for c in repo.rows(courses)],
        assignments=views(repo, repo.rows(assignments)),
        availability=week(repo),
        commitments=events(repo),
    )
