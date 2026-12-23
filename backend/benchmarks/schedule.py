"""Run from backend with uv run --frozen python -m benchmarks.schedule."""

import tracemalloc
from datetime import UTC, datetime, time
from statistics import median
from time import perf_counter

from app.scheduling.calendar import minute
from app.scheduling.engine import allocate
from app.scheduling.model import Rule, Session, Snapshot, Task
from app.scheduling.validator import validate


def run(n: int, days: int) -> None:
    now = datetime(2027, 1, 11, 8, tzinfo=UTC)
    start = minute(now) + 60
    tasks = tuple(
        Task(
            str(i),
            "assignment",
            70 if i % 4 else 120,
            start + (days - 1) * 1440 + 480,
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
    expected = allocate(s)
    timings = []
    checks = []
    for _ in range(3):
        t = perf_counter()
        plan = allocate(s)
        v = perf_counter()
        validate(s, plan)
        checks.append((perf_counter() - v) * 1000)
        timings.append((v - t) * 1000)
        assert plan == expected
    tracemalloc.start()
    validate(s, allocate(s))
    peak = tracemalloc.get_traced_memory()[1] / 1024
    tracemalloc.stop()
    print(
        n,
        days,
        round(median(timings), 2),
        round(median(checks), 2),
        plan.candidates,
        round(peak),
        sum(b.reserved + b.placed for b in plan.balances),
        sum(b.outstanding or 0 for b in plan.balances),
        plan.repairs,
    )


if __name__ == "__main__":
    print("tasks days engine_ms validator_ms candidates peak_KiB placed left repairs")
    for count in (10, 50, 100):
        for horizon in (7, 14):
            run(count, horizon)
