from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.api.v1.academic import router
from app.api.v1.identity import DB, current
from app.core.config import Settings
from app.db.connection import connect
from app.db.models import AuthSession, User

Row = dict[str, Any]
origin = "http://localhost:3000"


class Client(TestClient):
    def send_data(
        self,
        path: str,
        data: Row,
        method: str = "POST",
        status: int = 201,
        key: str | None = None,
        other: bool = False,
    ) -> Any:
        response = self.request(
            method,
            path,
            json=data,
            headers={"Idempotency-Key": key or str(uuid4()), "actor": str(int(other))},
        )
        assert response.status_code == status
        return response.json() if status != 204 else None

    def read(self, path: str, other: bool = False, status: int = 200) -> Any:
        response = self.get(path, headers={"actor": str(int(other))})
        assert response.status_code == status
        return response.json()


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[Client]:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DB_TARGET", "test")
    monkeypatch.setenv("AUTH_MODE", "disabled")
    engine = connect(Settings())
    app = FastAPI()
    app.state.engine = engine
    app.state.origins = [origin]
    app.include_router(router)
    ids = [uuid4(), uuid4()]

    def principal(request: Request, db: DB) -> tuple[User, AuthSession]:
        owner = db.get_one(
            User, ids[int(request.headers.get("actor", "0"))], with_for_update=True
        )
        return owner, AuthSession()

    app.dependency_overrides[current] = principal

    @app.get("/api/v1/revision")
    def revision(db: DB) -> int:
        return db.get_one(User, ids[0]).planning_revision

    with Session(engine) as db:
        assert (
            db.connection().exec_driver_sql("select current_database()").scalar_one()
            == "semesterflow_test"
        )
        db.add_all(User(id=i, firebase_uid=uuid4().hex) for i in ids)
        db.commit()
    try:
        token = "s" * 43
        with Client(
            app,
            base_url="http://testserver/api/v1/",
            headers={
                "origin": origin,
                "X-CSRF-Token": token,
                "cookie": "sf_csrf=" + token,
            },
        ) as client:
            yield client
    finally:
        with engine.begin() as conn:
            conn.execute(delete(User).where(User.id.in_(ids)))
        engine.dispose()


term = dict(title="Spring", starts_on="2027-01-01", ends_on="2027-05-01")


def task(api: Client, minutes: int | None = 180) -> str:
    t = api.send_data("terms", term)
    c = api.send_data("courses", dict(term_id=t["id"], title="Art"))
    a = api.send_data(
        "assignments",
        dict(course_id=c["id"], title="Portfolio", initial_estimate_minutes=minutes),
    )
    return "assignments/" + str(a["id"])


def test_terms(api: Client) -> None:
    key = str(uuid4())
    t = api.send_data("terms", term, key=key)
    assert api.send_data("terms", term, key=key) == t
    assert api.read("revision") == 1
    api.send_data("terms", dict(term, title="Other"), status=409, key=key)
    assert api.send_data("terms", term, key=key, other=True)["id"] != t["id"]
    api.send_data("terms", dict(term, user_id=str(uuid4())), status=422)
    api.send_data("terms", dict(term, ends_on="2025-01-01"), status=422)
    for row in (t, api.send_data("terms", term)):
        course = dict(title="Computing", code="CS", term_id=row["id"])
        api.send_data("courses", course, status=404, other=True)
        api.read("courses?term_id=" + row["id"], True, 404)
        c = api.send_data("courses", course)
        assert c["code"] == "CS" and "user_id" not in c
        path = "courses/" + c["id"]
        api.read(path, True, 404)
        api.send_data(path, dict(revision=1, title="Edited"), "PATCH", 200)
        api.send_data(path, dict(revision=1, title="Old"), "PATCH", 409)
        api.send_data(
            "terms/" + row["id"], dict(revision=1, confirmation="DELETE"), "DELETE", 409
        )
        api.send_data(path, dict(revision=2, archived=True), "PATCH", 200)
        api.send_data("assignments", dict(course_id=c["id"], title="Test"), status=409)
        api.send_data(path, dict(revision=3, archived=False), "PATCH", 200)
        assert api.read(path)["title"] == "Edited"
        api.send_data(path, dict(revision=4, confirmation="DELETE"), "DELETE", 204)
        api.read(path, status=404)
    assert (
        api.post(
            "terms", json=term, headers={"origin": "https://invalid.example"}
        ).status_code
        == 403
    )
    assert (
        api.post("terms", json=term, headers={"X-CSRF-Token": "bad"}).status_code == 403
    )


def test_deadlines(api: Client) -> None:
    path = task(api)
    assert api.read(path)["priority"] == "normal"
    due = dict(day="2027-11-07", clock="01:30", zone="America/New_York")
    for invalid in (
        due,
        dict(due, zone="Invalid"),
        dict(due, day="2027-03-14", clock="02:30"),
    ):
        api.send_data(path, dict(deadline=invalid, revision=1), "PATCH", 422)
    for rev, value in enumerate(
        (dict(day=due["day"]), dict(due, fold=0), dict(due, fold=1)), 1
    ):
        row = api.send_data(path, dict(deadline=value, revision=rev), "PATCH", 200)
        if rev == 1:
            assert row["due_at"] is None and row["pending_due_date"] == due["day"]
        else:
            assert f"T0{rev + 3}:30" in row["due_at"]
    assert api.read("assignments?state=open&due_from=2027-11-07T06:00:00Z") == [row]
    api.read("assignments?course_id=" + row["course_id"], True, 404)


def test_saved_assignment(api: Client) -> None:
    path = task(api)
    course = api.read(path)["course_id"]
    row = api.send_data(
        "assignments",
        dict(
            course_id=course,
            title="Demo",
            deadline=dict(day="2028-01-01", clock="12:00", zone="UTC"),
        ),
    )
    url = "assignments/" + row["id"]
    assert api.read(url) == row
    api.send_data(url, dict(revision=1, title="Updated"), "PATCH", 200)
    assert api.read(url)["due_at"] == row["due_at"]
    api.read(url, True, 404)
    assert not api.read("assignments", True)
