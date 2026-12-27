"""Run from backend with PYTHONPATH=tests:. python benchmarks/review.py."""

import tracemalloc
from time import perf_counter
from uuid import uuid4

import pytest
from test_academic import api, task, version


def measure() -> None:
    timings: dict[str, list[float]] = {"preview": [], "confirm": []}
    peaks: dict[str, list[int]] = {k: [] for k in timings}
    for _ in range(30):
        with pytest.MonkeyPatch.context() as mp:
            fixture = api.__wrapped__(mp)
            client = next(fixture)
            try:
                a = client.read(task(client))
                url = (
                    "syllabus-imports/"
                    + client.send_data(
                        "syllabus-imports", dict(course_id=a["course_id"])
                    )["id"]
                )
                text = "\n".join(f"Lab {j} due 2028-04-05 10:00 UTC" for j in range(10))
                lines = list(range(1, 11))
                tracemalloc.start()
                start = perf_counter()
                res = client.put(
                    url + "/content",
                    headers={
                        "Idempotency-Key": str(uuid4()),
                        "Content-Type": "text/plain",
                    },
                    content=text,
                )
                timings["preview"].append((perf_counter() - start) * 1000)
                peaks["preview"].append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
                assert res.status_code == 200
                p = client.send_data(
                    url + "/analyze",
                    dict(digest=res.json()["digest"], lines=lines, consent=True),
                )
                tracemalloc.start()
                start = perf_counter()
                result = client.send_data(
                    url + "/confirm", dict(version(p), selected=lines), status=200
                )
                timings["confirm"].append((perf_counter() - start) * 1000)
                peaks["confirm"].append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
                assert len(result["records"]) == 10
            finally:
                fixture.close()
    for k, times in timings.items():
        print(
            k,
            len(times),
            "first ms",
            round(times[0], 2),
            "p95 ms",
            round(sorted(times)[28], 2),
            "peak bytes",
            max(peaks[k]),
        )


if __name__ == "__main__":
    measure()
