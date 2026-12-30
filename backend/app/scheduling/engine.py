"""Chronological greedy placement with deterministic, local tail repair."""

from bisect import bisect_right
from collections import Counter
from graphlib import CycleError, TopologicalSorter

from .calendar import boundaries, expand, minute, union, windows
from .model import Balance, Proposal, Review, Session, Snapshot, Span, Task
from .validator import validate


def reasons(
    t: Task,
    left: int | None,
    now: int,
    end: int,
    minimum: int,
    free: bool,
    blocked: bool,
) -> tuple[str, ...]:
    labels = []
    if t.review:
        return ("confirm completion",)
    if left == 0:
        return ()
    if left is None:
        labels.append("unknown estimate")
    if t.due is None:
        labels.append("confirm time" if t.pending_date else "missing deadline")
    elif t.due <= now:
        labels.append("passed deadline")
    elif t.due > end:
        labels.append("beyond horizon")
    if left and left < minimum:
        labels.append("below minimum")
    if blocked:
        labels.append("unresolved prerequisite")
    if not free:
        labels.append("no availability")
    return tuple(labels or ["not placed"])


def trim(
    lo: int, hi: int, rest: int, busy: list[Span], before: bool, after: bool
) -> tuple[int, int]:
    """First and last qualifying rest in the gap between two bookings."""
    if before:
        x = lo
        for b in busy:
            if b.start >= x + rest:
                break
            x = max(x, b.end)
        lo = x + rest
    if after:
        y = hi
        for b in reversed(busy):
            if b.end <= y - rest:
                break
            y = min(y, b.start)
        hi = y - rest
    return lo, hi


def open_gaps(
    s: Snapshot,
    first: int,
    bounds: tuple[int, ...],
    busy: list[Span],
    free: list[Span],
    history: list[Session],
    sessions: list[Session],
    used: Counter[int],
) -> list[Span]:
    end = bounds[-1]
    result = []
    previous = history[-1].end if history else None
    for next_start, next_end in [(r.start, r.end) for r in sessions] + [(end, end)]:
        lo, hi = trim(
            previous if previous is not None else first,
            next_start,
            s.rest,
            busy,
            previous is not None,
            next_end != end or next_start != end,
        )
        for w in free:
            if w.start >= hi:
                break
            a, b = max(w.start, lo, first), min(w.end, hi)
            if (
                b - a >= s.minimum
                and s.cap - used[bisect_right(bounds, a) - 1] >= s.minimum
            ):
                result.append(Span(a, b))
        previous = next_end
    return result


def allocate(
    s: Snapshot, *, routine: tuple[Session, ...] = (), protect: bool = False
) -> Proposal:
    bounds = boundaries(s)
    now = minute(s.clock)
    first = minute(s.clock, True) + 10
    end = bounds[-1]
    spans = expand(s)
    free = windows(spans, bounds)
    busy = union(t for t in spans if t.kind in ("essential", "unavailable"))
    tasks = {t.key: t for t in s.tasks}
    if len(tasks) != len(s.tasks):
        raise Review("Duplicate task identity.")
    try:
        order = tuple(
            TopologicalSorter({t.key: t.requires for t in s.tasks}).static_order()
        )
    except CycleError:
        raise Review("Correct cyclic prerequisites.") from None
    for t in s.tasks:
        if any(
            k not in tasks or tasks[k].assignment != t.assignment for k in t.requires
        ):
            raise Review("Correct missing or unrelated prerequisites.")

    def day(m: int) -> int:
        return bisect_right(bounds, m) - 1

    history = sorted(r for r in s.reservations if r.end <= now)
    sessions = sorted(r for r in s.reservations if r.end > now)
    reserved: Counter[str] = Counter()
    used: Counter[int] = Counter()
    placed: Counter[str] = Counter()
    ends: Counter[str] = Counter()
    latest = {k: end for k in tasks}
    for r in history + sessions:
        used[day(r.start)] += r.end - r.start
        if r.end <= now:
            continue
        if not r.fixed or r.task not in tasks or r.end > end:
            raise Review("Check locks and in-progress work, or extend the horizon.")
        reserved[r.task] += r.end - max(now, r.start)
        ends[r.task] = max(ends[r.task], r.end)
        for k in tasks[r.task].requires:
            latest[k] = min(latest[k], r.start)
    left = {k: (t.minutes or 0) - reserved[k] for k, t in tasks.items()}
    if any(n < 0 for n in left.values()):
        raise Review(
            "Reserved time exceeds remaining work. Review locks or current study."
        )

    effective = {k: min(latest[k], t.due or end) for k, t in tasks.items()}
    for child in reversed(order):
        for parent in tasks[child].requires:
            effective[parent] = min(effective[parent], effective[child])
    favorites: dict[str, list[Session]] = {}
    for block in routine:
        if not block.fixed and block.start >= first:
            favorites.setdefault(block.task, []).append(block)

    def ready(t: Task) -> bool:
        return all(tasks[k].minutes is not None and not left[k] for k in t.requires)

    def release(t: Task) -> int:
        return max([first] + [ends[k] for k in t.requires])

    def cutoff(t: Task) -> int:
        return min(latest[t.key], t.due or 0)

    candidates = repairs = pair_checks = consolidation_checks = 0

    def room_end(i: int, block: Session) -> int:
        """Latest legal end at this start, including rest before the next block."""
        window = next(w for w in free if w.start <= block.start and block.end <= w.end)
        stop = window.end
        if i + 1 < len(sessions):
            _, latest_end = trim(
                block.start, sessions[i + 1].start, s.rest, busy, False, True
            )
            stop = min(stop, latest_end)
        return stop

    def consolidate() -> bool:
        """Join two fragments only with a legal replacement for the freed slot."""
        nonlocal candidates, repairs, consolidation_checks
        for i, a in enumerate(sessions[:-1]):
            b = sessions[i + 1]
            if a.fixed or b.fixed or a.task != b.task:
                continue
            if consolidation_checks >= 128:
                return False
            consolidation_checks += 1
            candidates += 1
            d = day(a.start)
            length = a.end - a.start
            finish = b.end + length
            if (
                d != day(b.start)
                or finish - b.start > s.maximum
                or finish > cutoff(tasks[a.task])
                or finish > room_end(i + 1, b)
                or s.cap - used[d] < s.minimum
            ):
                continue
            # A later dependent cannot overlap the extended block. An earlier
            # dependent was already impossible because B had not finished.
            options = []
            for k in sorted(tasks):
                t = tasks[k]
                if k == a.task or left[k] < s.minimum or not ready(t) or t.due is None:
                    continue
                if consolidation_checks >= 128:
                    return False
                consolidation_checks += 1
                candidates += 1
                # The replacement stays inside A, preserving both adjacent gaps.
                if release(t) > a.start:
                    continue
                space = min(length, cutoff(t) - a.start, s.cap - used[d])
                if space >= s.minimum:
                    options.append(
                        (space - left[k], t.due, t.priority, t.assignment, k, space)
                    )
            if not options:
                continue
            _, _, _, _, key, available = min(options)
            gain = min(left[key], available)
            sessions[i] = Session(a.start, a.start + gain, key)
            sessions[i + 1] = Session(b.start, finish, b.task)
            ends[b.task] = max(ends[b.task], finish)
            ends[key] = max(ends[key], a.start + gain)
            placed[key] += gain
            left[key] -= gain
            used[d] += gain
            repairs += 1
            return True
        return False

    def exchange() -> bool:
        """Exchange adjacent sessions only for a strict per-task improvement."""
        nonlocal candidates, repairs, pair_checks
        for i, (a, b) in enumerate(zip(sessions, sessions[1:], strict=False)):
            if pair_checks >= 128:
                break
            if a.fixed or b.fixed or a.task == b.task or not left[a.task]:
                continue
            pair_checks += 1
            candidates += 1
            d = day(a.start)
            short, old = b.end - b.start, a.end - a.start
            # Moving B entirely inside A's original slot preserves its deadline,
            # adjacent rest and successor order. Its prerequisites must still fit.
            if day(b.start) != d or short > old or release(tasks[b.task]) > a.start:
                continue
            # A is unfinished so it has no scheduled unlocked successors.
            # cutoff includes the earliest fixed successor, if present.
            stop = min(room_end(i + 1, b), cutoff(tasks[a.task]))
            gain = min(
                left[a.task], s.maximum - old, s.cap - used[d], stop - b.start - old
            )
            if gain <= 0:
                continue
            sessions[i] = Session(a.start, a.start + short, b.task)
            sessions[i + 1] = Session(b.start, b.start + old + gain, a.task)
            for key in (a.task, b.task):
                ends[key] = max(r.end for r in sessions if r.task == key)
            left[a.task] -= gain
            placed[a.task] += gain
            used[d] += gain
            repairs += 1
            return True
        return False

    # Extending a prerequisite may release another task. Iterate to a fixed point.
    while True:
        previous_total = sum(placed.values())
        while True:
            slots = open_gaps(s, first, bounds, busy, free, history, sessions, used)
            options = []
            preserved = []
            for k, t in tasks.items():
                if left[k] < s.minimum or not ready(t) or t.due is None:
                    continue
                earliest = release(t)
                limit = cutoff(t)
                cap: Counter[int] = Counter()
                choice = None
                for w in slots:
                    if w.start >= limit:
                        break
                    candidates += 1
                    a = max(w.start, earliest)
                    d = day(w.start)
                    size = min(min(limit, w.end) - a, s.cap - used[d])
                    if size < s.minimum:
                        continue
                    cap[d] = min(s.cap - used[d], cap[d] + size)
                    for old in favorites.get(k, ()):
                        candidates += 1
                        if candidates > 2000000:
                            raise Review("Reduce the recovery horizon.")
                        n = old.end - old.start
                        if (
                            a <= old.start
                            and old.end <= min(limit, w.end)
                            and s.minimum <= n <= min(left[k], s.maximum, size)
                            and (n == left[k] or left[k] - n >= s.minimum)
                            and (
                                not any(k in child.requires for child in tasks.values())
                                or old.start == a
                            )
                        ):
                            preserved.append((effective[k], old.start, k, n))
                    if choice is None:
                        choice = (a, size)
                if choice:
                    start, space = choice
                    slack = sum(cap.values()) - left[k]
                    options.append(
                        (start, slack, t.due, t.priority, t.assignment, k, space)
                    )
            if not options:
                break
            if preserved:
                _, start, key, space = min(preserved)
                slack = 0
            elif protect:
                start, slack, _, _, _, key, space = min(
                    options, key=lambda item: (effective[item[5]], item)
                )
            else:
                start, slack, _, _, _, key, space = min(options)
            full = min(space, s.maximum, left[key])
            length = (
                full if slack <= s.rest or full == left[key] else min(full, s.preferred)
            )
            # One bounded repartition per allocation. Avoid a stranded sub-minimum tail.
            if 0 < left[key] - length < s.minimum:
                if full == left[key]:
                    length = full
                elif left[key] >= 2 * s.minimum and repairs < 128:
                    length = left[key] - s.minimum
                    repairs += 1
            sessions.append(Session(start, start + length, key))
            sessions.sort()
            used[day(start)] += length
            ends[key] = max(ends[key], start + length)
            left[key] -= length
            placed[key] += length
            if len(sessions) > 512 or candidates > 2000000:
                raise Review("Choose a shorter horizon or larger session minimum.")
        # Exhaust extensions without moving locks or consuming a qualifying break.
        for i, r in enumerate(sessions):
            if r.fixed or not left[r.task]:
                continue
            t = tasks[r.task]
            w = next(w for w in free if w.start <= r.start and r.end <= w.end)
            prev = sessions[i - 1] if i else (history[-1] if history else None)
            following = sessions[i + 1] if i + 1 < len(sessions) else None
            low, high = trim(
                prev.end if prev else first,
                following.start if following else end,
                s.rest,
                busy,
                bool(prev),
                bool(following),
            )
            room = min(
                s.maximum - (r.end - r.start), s.cap - used[day(r.start)], left[r.task]
            )
            extra = min(room, max(0, min(w.end, high, cutoff(t)) - r.end))
            early = min(room - extra, max(0, r.start - max(w.start, low, release(t))))
            sessions[i] = Session(r.start - early, r.end + extra, r.task)
            ends[r.task] = max(ends[r.task], r.end + extra)
            left[r.task] -= early + extra
            placed[r.task] += early + extra
            used[day(r.start)] += early + extra
        if (
            sum(placed.values()) == previous_total
            and not exchange()
            and not consolidate()
        ):
            break
    balances = []
    for k, t in sorted(tasks.items()):
        pending = left[k] if t.minutes is not None else None
        labels = reasons(t, pending, now, end, s.minimum, bool(free), not ready(t))
        balances.append(Balance(k, t.minutes, reserved[k], placed[k], pending, labels))
    state = (
        "no work"
        if not tasks
        else "blocked"
        if not sessions
        else "partial"
        if any(b.reasons for b in balances)
        else "complete"
    )
    proposal = Proposal(
        s.owner,
        tuple(sessions),
        tuple(balances),
        state,
        sum(t.minutes is None for t in tasks.values()),
        tuple(x for x in spans if x.kind != "available"),
        candidates,
        repairs,
    )
    return proposal


def generate(s: Snapshot) -> Proposal:
    proposal = allocate(s)
    validate(s, proposal)
    return proposal
