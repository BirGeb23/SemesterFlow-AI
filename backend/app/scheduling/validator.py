"""Independent minute occupancy oracle. No engine imports or placement predicates."""

from bisect import bisect_right
from collections import Counter

from .calendar import boundaries, expand, minute
from .model import Proposal, Review, Snapshot


def require(ok: bool) -> None:
    if not ok:
        raise Review("Schedule validation failed. Review constraints and reservations.")


def validate(s: Snapshot, p: Proposal) -> None:
    days = boundaries(s)
    start, end = days[0], days[-1]
    now = minute(s.clock)
    earliest = minute(s.clock, True) + 10
    tasks = {t.key: t for t in s.tasks}
    require(p.owner == s.owner and len(tasks) == len(s.tasks))
    spans = expand(s)
    require(p.protected == tuple(x for x in spans if x.kind != "available"))
    allowed: set[int] = set()
    blocked: set[int] = set()
    nonrest: set[int] = set()
    for w in spans:
        ticks = range(max(start - s.rest, w.start), min(end, w.end))
        if w.kind == "available":
            allowed.update(ticks)
        else:
            blocked.update(ticks)
        if w.kind in {"essential", "unavailable"}:
            nonrest.update(ticks)
    allowed -= blocked
    allowed = {m for m in allowed if m >= start}

    def day(m: int) -> int:
        return bisect_right(days, m) - 1

    def rested(a: int, b: int) -> bool:
        if b - a < s.rest:
            return False
        if not nonrest:
            return True
        run = 0
        for m in range(a, b):
            run = 0 if m in nonrest else run + 1
            if run >= s.rest:
                return True
        return False

    fixed = sorted(r for r in s.reservations if r.end > now)
    require(fixed == sorted(r for r in p.sessions if r.fixed))
    history = sorted(r for r in s.reservations if r.end <= now)
    previous = history[-1] if history else None
    spent: Counter[int] = Counter()
    for old in history:
        spent[day(old.start)] += old.end - old.start
    locked: Counter[str] = Counter()
    new: Counter[str] = Counter()
    finish: dict[str, int] = {}
    first: dict[str, int] = {}
    taken: set[int] = set()
    ordered = sorted(p.sessions)
    for r in ordered:
        require(r.task in tasks)
        t = tasks[r.task]
        n = r.end - r.start
        require(
            t.minutes is not None
            and not t.review
            and t.due is not None
            and r.end <= t.due
        )
        require(start <= r.start < r.end <= end and day(r.start) == day(r.end - 1))
        require(s.minimum <= n <= s.maximum and (r.fixed or r.start >= earliest))
        require(previous is None or rested(previous.end, r.start))
        require(all(m in allowed and m not in taken for m in range(r.start, r.end)))
        taken.update(range(r.start, r.end))
        spent[day(r.start)] += n
        require(spent[day(r.start)] <= s.cap)
        if r.fixed:
            locked[r.task] += r.end - max(r.start, now)
        else:
            new[r.task] += n
        first.setdefault(r.task, r.start)
        finish[r.task] = r.end
        previous = r
    left = {k: (t.minutes or 0) - locked[k] - new[k] for k, t in tasks.items()}
    require(
        len(p.balances) == len(tasks) and {b.task for b in p.balances} == set(tasks)
    )
    require(p.unknown == sum(t.minutes is None for t in s.tasks))
    state = (
        "no work"
        if not tasks
        else "blocked"
        if not ordered
        else "partial"
        if any(t.review or t.minutes is None or left[k] for k, t in tasks.items())
        else "complete"
    )
    require(p.state == state)
    # Enumerate all starts of legal minimum-length blocks once per snapshot.
    insertions: list[int] = []
    begins = [r.start for r in ordered]
    run = 0
    for m in range(max(start, earliest), end):
        if m in days:
            run = 0
        run = run + 1 if m in allowed and m not in taken else 0
        if run < s.minimum or spent[day(m)] + s.minimum > s.cap:
            continue
        a = m + 1 - s.minimum
        i = bisect_right(begins, a)
        prev = ordered[i - 1] if i else (history[-1] if history else None)
        if prev and not rested(prev.end, a):
            continue
        if i < len(ordered) and not rested(m + 1, ordered[i].start):
            continue
        insertions.append(a)
    for b in p.balances:
        k = b.task
        task = tasks[k]
        require(
            left[k] >= 0
            and b.pending == task.minutes
            and b.reserved == locked[k]
            and b.placed == new[k]
        )
        require(b.outstanding == (None if task.minutes is None else left[k]))
        require(
            all(
                a in tasks and tasks[a].assignment == task.assignment and a != k
                for a in task.requires
            )
        )
        waiting = any(tasks[a].minutes is None or left[a] != 0 for a in task.requires)
        release = max([finish.get(a, start) for a in task.requires] + [start])
        if k in first:
            require(not waiting and release <= first[k])
        require(bool(b.reasons) == (task.review or task.minutes is None or left[k] > 0))
        if task.minutes is None:
            require("unknown estimate" in b.reasons)
        if task.review:
            require("confirm completion" in b.reasons)
        if waiting and not task.review:
            require("unresolved prerequisite" in b.reasons)
        if not left[k] or waiting or task.due is None:
            continue
        if task.due <= now:
            require("passed deadline" in b.reasons)
        if task.due > end:
            require("beyond horizon" in b.reasons)
        if left[k] < s.minimum:
            require("below minimum" in b.reasons)
        if not allowed:
            require("no availability" in b.reasons)
        if left[k] >= s.minimum:
            require(
                not any(a >= release and a + s.minimum <= task.due for a in insertions)
            )
        for index, r in enumerate(ordered):
            if (
                r.task != k
                or r.fixed
                or r.end - r.start >= s.maximum
                or spent[day(r.start)] >= s.cap
            ):
                continue
            before = ordered[index - 1] if index else (history[-1] if history else None)
            after = ordered[index + 1] if index + 1 < len(ordered) else None
            for m in (r.start - 1, r.end):
                if m not in allowed or m in taken or day(m) != day(r.start):
                    continue
                if m < max(release, earliest) or m >= task.due:
                    continue
                if before and not rested(before.end, min(m, r.start)):
                    continue
                if after and not rested(max(r.end, m + 1), after.start):
                    continue
                raise Review("A session can be extended. Regenerate for review.")
