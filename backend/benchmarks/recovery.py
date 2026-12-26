"""Synthetic deadline groups with overlapping windows, prerequisites and a lock."""

import tracemalloc
from dataclasses import replace
from datetime import UTC, datetime, time
from statistics import median
from time import perf_counter

from app.scheduling.calendar import minute
from app.scheduling.engine import generate
from app.scheduling.model import Rule, Session, Snapshot, Span, Task
from app.scheduling.recovery import compare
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
    old = generate(s).sessions
    s = replace(s, intervals=(Span(start + 180, start + 300, "unavailable"),))

    def evaluate() -> object:
        return compare(s, old, assess(s))

    expected = evaluate()
    assert expected
    elapsed = []
    for _ in range(15):
        t = perf_counter()
        result = evaluate()
        elapsed.append((perf_counter() - t) * 1000)
        assert result == expected
    tracemalloc.start()
    evaluate()
    peak = tracemalloc.get_traced_memory()[1] / 1024
    tracemalloc.stop()
    print(n, days, round(median(elapsed), 3), round(peak, 1))
    assert median(elapsed) < 250 and peak < 16384


if __name__ == "__main__":
    for count in (10, 50, 100):
        for horizon in (7, 14):
            run(count, horizon)
