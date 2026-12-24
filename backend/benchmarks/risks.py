"""Synthetic deadline groups with overlapping windows, prerequisites and a lock."""

import tracemalloc
from datetime import UTC, datetime, time
from statistics import median
from time import perf_counter

from app.scheduling.calendar import minute
from app.scheduling.model import Rule, Session, Snapshot, Task
from app.scheduling.risk import assess


def run(n: int, days: int) -> None:
    now = datetime(2027, 1, 11, 8, tzinfo=UTC)
    start = minute(now) + 60
    tasks = tuple(
        Task(
            str(i),
            "coursework",
            70 if i % 4 else 120,
            start + 1440 * ((i // 3) % days) + 480,
            i % 3,
            (str(i - 1),) if i % 3 == 2 else (),
        )
        for i in range(n)
    )
    rules = tuple(
        Rule(i, time(hour), time(17), False, "UTC", now.date(), None, "available")
        for i in range(7)
        for hour in (9, 11)
    )
    s = Snapshot(
        "test",
        1,
        None,
        now,
        "UTC",
        days,
        tasks,
        rules,
        reservations=(Session(start, start + 60, "0", True),),
        maximum=60,
    )
    expected = assess(s)
    assert expected["capacity"] is not None
    elapsed = []
    for _ in range(15):
        t = perf_counter()
        result = assess(s)
        elapsed.append((perf_counter() - t) * 1000)
        assert result == expected
    tracemalloc.start()
    assess(s)
    peak = tracemalloc.get_traced_memory()[1] / 1024
    tracemalloc.stop()
    print(
        n, days, round(median(elapsed), 3), round(peak, 1), expected["minimum_shortage"]
    )


if __name__ == "__main__":
    print("tasks days median_ms peak_KiB minimum_shortage")
    for count in (10, 50, 100):
        for horizon in (7, 14):
            run(count, horizon)
