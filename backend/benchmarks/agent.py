"""Sequential synthetic FastAPI benchmark using the loopback test stack."""

import os
import platform
import statistics
import time
import tracemalloc
from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.v1.schedule import clock
from app.main import create_app
from app.services.agent import REGISTRY


def run() -> None:
    if (
        os.getenv("APP_ENV"),
        os.getenv("DB_TARGET"),
        os.getenv("AUTH_MODE"),
        os.getenv("FIREBASE_AUTH_EMULATOR_HOST"),
    ) != ("test", "test", "emulator", "127.0.0.1:9099"):
        raise RuntimeError("Requires isolated Auth and test DB")
    app = create_app()
    app.dependency_overrides[clock] = lambda: datetime(2027, 1, 11, 8, tzinfo=UTC)
    print(platform.platform(), platform.python_version())
    with TestClient(app, base_url="http://localhost:3000/api/v1/") as client:
        csrf = client.get("auth/csrf").json()["csrf"]
        client.headers.update({"origin": "http://localhost:3000", "X-CSRF-Token": csrf})

        def send(path: str, body: object, method: str = "POST") -> bytes:
            res = client.request(
                method, path, json=body, headers={"Idempotency-Key": str(uuid4())}
            )
            if not res.is_success:
                raise RuntimeError((path, res.status_code))
            return res.content

        account = dict(email=f"{uuid4()}@example.test", password=str(uuid4()))
        send("auth/register", account)
        client.headers["X-CSRF-Token"] = client.get("auth/csrf").json()["csrf"]
        try:
            import json

            term = json.loads(
                send(
                    "terms",
                    dict(title="Spring", starts_on="2027-01-01", ends_on="2027-06-01"),
                )
            )
            course = json.loads(
                send("courses", dict(title="Synthetic", term_id=term["id"]))
            )
            for i in range(10):
                send(
                    "assignments",
                    dict(
                        title=f"Task {i}",
                        course_id=course["id"],
                        initial_estimate_minutes=60,
                        deadline=dict(day="2027-01-11", clock="14:00", zone="UTC"),
                    ),
                )
            rev = client.get("availability").json()["revision"]
            send(
                "availability",
                dict(
                    revision=rev,
                    rules=[
                        dict(
                            kind="available",
                            weekday=0,
                            local_start="09:00",
                            local_end="15:00",
                            zone="UTC",
                            effective_from="2027-01-11",
                            ends_next_day=False,
                        )
                    ],
                ),
                "PUT",
            )
            calls = [dict(id=f"c{i}", name=k, args={}) for i, k in enumerate(REGISTRY)]
            for seq in [[c] for c in calls] + [calls]:
                body = dict(days=7, calls=seq)

                def measure(payload: object = body) -> tuple[float, bytes]:
                    start = time.perf_counter()
                    result = send("agent/mock", payload)
                    return (time.perf_counter() - start) * 1000, result

                first, expected = measure()
                warm = []
                for _ in range(20):
                    elapsed, value = measure()
                    assert value == expected
                    warm.append(elapsed)
                tracemalloc.start()
                assert measure()[1] == expected
                peak = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
                print(
                    seq[0]["name"] if len(seq) == 1 else "all",
                    round(first, 2),
                    round(statistics.median(warm), 2),
                    round(sorted(warm)[18], 2),
                    round(peak / 1024, 1),
                    len(expected),
                )
        finally:
            send("auth/reauthenticate", account)
            send("me", dict(confirmation="DELETE"), "DELETE")


if __name__ == "__main__":
    run()
