"""Compare placements using the same remaining-work ledger and deadline bounds."""

from collections import Counter
from dataclasses import asdict
from typing import Any

from .calendar import boundaries, minute
from .model import Proposal, Review, Session, Snapshot
from .validator import validate

Row = dict[str, Any]


def movement(old: tuple[Session, ...], new: tuple[Session, ...], now: int) -> Row:
    """Intersect disjoint intervals per task before matching displaced minutes."""

    def totals(blocks: tuple[Session, ...]) -> Counter[str]:
        counts: Counter[str] = Counter()
        for b in blocks:
            counts[b.task] += max(0, b.end - max(now, b.start))
        return counts

    before, after = totals(old), totals(new)
    same = sum((before & after).values())
    unchanged = {(r.task, r.start, r.end) for r in old if r.end > now}
    exact = [r for r in new if (r.task, r.start, r.end) in unchanged]
    overlap = 0
    i = j = 0
    while i < len(old) and j < len(new):
        a, b = old[i], new[j]
        if a.task == b.task:
            overlap += max(0, min(a.end, b.end) - max(a.start, b.start, now))
        if a.end <= b.end:
            i += 1
        else:
            j += 1
    return dict(
        unchanged=len(exact),
        retained=overlap,
        moved=same - overlap,
        removed=before.total() - same,
        added=after.total() - same,
    )


def measure(s: Snapshot, old: tuple[Session, ...], p: Proposal, risk: Row) -> Row:
    validate(s, p)
    now = minute(s.clock)
    end = boundaries(s)[-1]
    tasks = {t.key: t for t in s.tasks}
    fixed = placed = gap = 0
    by_due: Counter[int] = Counter()
    for b in p.balances:
        t = tasks[b.task]
        if t.minutes is None or t.due is None or not now < t.due <= end:
            continue
        if t.minutes != b.reserved + b.placed + (b.outstanding or 0):
            raise Review("Recovery balance mismatch.")
        fixed += b.reserved
        placed += b.placed
        by_due[t.due] += b.outstanding or 0
    prefixes = []
    for row in risk["deadlines"]:
        gap += by_due[minute(row["due"])]
        if gap < (row["shortage"] or 0):
            raise Review("Recovery deadline evidence conflicts with placement.")
        prefixes.append(gap)
    if gap != by_due.total() or gap < (risk["minimum_shortage"] or 0):
        raise Review("Recovery evidence conflicts with placement.")
    return dict(
        **movement(old, p.sessions, now),
        fixed=fixed,
        placed=placed,
        gap=gap,
        prefixes=prefixes,
        partial=p.state != "complete",
        balances=[asdict(b) for b in p.balances],
        blocks=[asdict(b) for b in p.sessions],
    )


def rank(option: Row) -> tuple[Any, ...]:
    return (
        option["prefixes"],
        option["gap"],
        -option["unchanged"],
        -option["retained"],
        option["moved"],
        option["strategy"],
    )


def compare(
    s: Snapshot, old: tuple[Session, ...], risk: Row
) -> list[tuple[Row, Proposal]]:
    from .engine import allocate

    if any(b.end > boundaries(s)[-1] for b in old):
        raise Review("Extend the horizon to cover all future sessions.")
    choices: list[tuple[Row, Proposal]] = []
    for name in ("routine", "deadlines"):
        p = allocate(
            s, routine=old if name == "routine" else (), protect=name == "deadlines"
        )
        stats = measure(s, old, p, risk)
        if p.state in ("complete", "partial") and not any(
            other.sessions == p.sessions for _, other in choices
        ):
            choices.append((dict(stats, strategy=name), p))
    return sorted(choices, key=lambda pair: rank(pair[0]))
