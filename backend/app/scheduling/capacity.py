"""Optimistic shared capacity under explicit calendar and booking constraints."""

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass

from .calendar import boundaries, expand, minute, windows
from .model import Review, Snapshot, Span


@dataclass(frozen=True)
class Ledger:
    coverage: str
    credits: dict[str, int]
    starts: tuple[int, ...]
    ends: tuple[int, ...]
    totals: tuple[int, ...]

    def through(self, deadline: int) -> int:
        i = bisect_right(self.starts, deadline) - 1
        if i < 0:
            return 0
        return self.totals[i] - max(0, self.ends[i] - deadline)


def ledger(s: Snapshot) -> Ledger:
    dates = boundaries(s)
    now = minute(s.clock)
    spans = expand(s)
    configured = any(r.kind == "available" for r in s.rules) or any(
        r.kind == "available" for r in s.intervals
    )
    if not configured:
        raise Review("missing_availability")
    if not any(w.kind == "available" and w.end > dates[0] for w in spans):
        raise Review("outside_coverage")
    if any(t.second or t.microsecond for r in s.rules for t in (r.start, r.end)):
        raise Review("partial_record")
    free = windows(spans, dates)
    tasks = {t.key: t for t in s.tasks}
    spent: Counter[int] = Counter()
    credit: Counter[str] = Counter()
    previous = None
    occupied = []
    for r in sorted(s.reservations):
        d = bisect_right(dates, r.start) - 1
        if r.start >= r.end or (previous and r.start < previous.end):
            raise Review("reservation_conflict")
        if r.start < dates[0] < r.end:
            raise Review("reservation_conflict")
        if d >= 0:
            spent[d] += r.end - r.start
            if spent[d] > s.cap:
                raise Review("reservation_conflict")
        if r.end > now:
            task = tasks.get(r.task)
            if (
                not r.fixed
                or task is None
                or task.review
                or task.minutes is None
                or task.due is None
                or r.end > task.due
                or not s.minimum <= r.end - r.start <= s.maximum
                or not any(w.start <= r.start and w.end >= r.end for w in free)
            ):
                raise Review("reservation_conflict")
            if previous:
                cursor = previous.end
                for w in spans:
                    if w.kind not in ("essential", "unavailable") or w.end <= cursor:
                        continue
                    if w.start >= cursor + s.rest:
                        break
                    cursor = max(cursor, w.end)
                if cursor + s.rest > r.start:
                    raise Review("reservation_conflict")
            if any(
                k not in tasks or tasks[k].minutes != credit[k] for k in task.requires
            ):
                raise Review("reservation_prerequisite")
            credit[r.task] += r.end - max(now, r.start)
            if credit[r.task] > task.minutes:
                raise Review("reservation_conflict")
            occupied.append(Span(r.start, r.end, "reserved"))
        previous = r
    starts = []
    ends = []
    totals = []
    total = 0
    for w in windows((*spans, *occupied), dates) if occupied else free:
        start = max(w.start, now)
        d = bisect_right(dates, start) - 1
        n = min(w.end - start, s.cap - spent[d])
        if n > 0:
            starts.append(start)
            ends.append(start + n)
            spent[d] += n
            total += n
            totals.append(total)
    return Ledger(
        "declared" if total or occupied else "zero",
        dict(credit),
        tuple(starts),
        tuple(ends),
        tuple(totals),
    )
