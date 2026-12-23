from dataclasses import replace
from datetime import UTC, datetime
from itertools import product

import pytest

from app.scheduling.calendar import minute
from app.scheduling.engine import generate
from app.scheduling.model import (
    Balance,
    Proposal,
    Review,
    Session,
    Snapshot,
    Span,
    Task,
)
from app.scheduling.validator import validate

clock = datetime(2027, 1, 11, 8, tzinfo=UTC)
X = minute(clock) + 60
a = Task("a", "a", 120, X + 130)
base = Snapshot(
    "u",
    1,
    None,
    clock,
    "UTC",
    1,
    (a,),
    intervals=(Span(X, X + 130), Span(X + 60, X + 70, "break")),
)


def test_solved() -> None:
    plan = generate(base)
    assert plan.state == "complete"
    assert plan.sessions == (Session(X, X + 60, "a"), Session(X + 70, X + 130, "a"))
    shortage = generate(replace(base, tasks=(replace(a, minutes=180),)))
    assert shortage.state == "partial" and shortage.balances[0].outstanding == 60
    assert shortage.sessions == plan.sessions
    assert generate(replace(base, tasks=())).state == "no work"
    assert generate(replace(base, intervals=())).state == "blocked"


def test_independent_enumeration() -> None:
    # Exhaustively enumerate possible durations for two tiny disjoint windows.
    for u, v in product(range(2, 6), repeat=2):
        for n in {i + j for i, j in product(range(2, u + 1), range(2, v + 1))}:
            s = replace(
                base,
                minimum=2,
                preferred=3,
                maximum=5,
                rest=2,
                tasks=(replace(a, minutes=n),),
                intervals=(Span(X, X + u), Span(X + u + 2, X + u + v + 2)),
            )
            assert generate(s).state == "complete"


def test_order_and_deps() -> None:
    one = replace(a, minutes=60)
    two = replace(one, key="b", priority=0)
    s = replace(base, tasks=(one, two))
    p = generate(s)
    assert p == generate(replace(s, tasks=(two, one), intervals=s.intervals[::-1]))
    assert p.sessions[0].task == "b"
    for other in [
        replace(two, priority=1),
        replace(two, requires=("a",)),
        replace(two, due=X + 180),
    ]:
        result = generate(replace(s, tasks=(other, one)))
        assert result.sessions[0].task == "a" and result.state == "complete"
    with pytest.raises(Review):
        generate(
            replace(
                s, tasks=(replace(one, requires=("b",)), replace(two, requires=("a",)))
            )
        )
    s = replace(s, tasks=(replace(one, minutes=None), replace(two, requires=("a",))))
    p = generate(s)
    assert p.unknown == 1 and "unresolved prerequisite" in p.balances[1].reasons
    root = replace(one, minutes=25)
    diamond = (
        root,
        replace(root, key="b", requires=("a",)),
        replace(root, key="c", requires=("a",)),
        replace(root, key="d", requires=("c", "b")),
    )
    assert (
        generate(replace(base, tasks=diamond, intervals=(Span(X, X + 130),))).state
        == "complete"
    )


def test_unresolved() -> None:
    for t, label in [
        (replace(a, due=None), "missing deadline"),
        (replace(a, due=None, pending_date=True), "confirm time"),
        (replace(a, minutes=15), "below minimum"),
        (replace(a, due=X - 60), "passed deadline"),
        (replace(a, minutes=300, due=X + 3000), "beyond horizon"),
    ]:
        p = generate(replace(base, tasks=(t,)))
        assert label in p.balances[0].reasons
    plan = generate(replace(base, tasks=(replace(a, minutes=70),), maximum=50))
    assert [r.end - r.start for r in plan.sessions] == [45, 25] and plan.repairs == 1


def test_locked_and_elapsed() -> None:
    lock = Session(X, X + 60, "a", True)
    s = replace(base, reservations=(lock,), cap=120)
    p = generate(s)
    assert p.sessions[0] == lock and p.balances[0].reserved == 60
    for altered in (
        replace(s, tasks=()),
        replace(s, tasks=(replace(a, minutes=30),)),
        replace(s, intervals=()),
        replace(s, reservations=(replace(lock, start=X + 1440, end=X + 1500),)),
    ):
        with pytest.raises(Review):
            generate(altered)
    running = replace(
        s,
        clock=datetime(2027, 1, 11, 9, 20, tzinfo=UTC),
        tasks=(replace(a, minutes=100),),
    )
    assert generate(running).balances[0].reserved == 40
    assert generate(running).balances[0].placed == 60
    elapsed = replace(s, clock=datetime(2027, 1, 11, 10, tzinfo=UTC))
    assert generate(elapsed).balances[0].outstanding == 60
    assert generate(elapsed).balances[0].reserved == 0
    dep = replace(a, key="b", minutes=60, requires=("a",))
    s = replace(
        s,
        tasks=(replace(a, minutes=60), dep),
        reservations=(lock, Session(X + 70, X + 130, "b", True)),
    )
    assert generate(s).state == "complete"
    with pytest.raises(Review):
        generate(
            replace(
                s,
                reservations=(
                    replace(lock, task="b"),
                    replace(s.reservations[1], task="a"),
                ),
            )
        )


def test_rest_and_midnight() -> None:
    midnight = X + 900
    s = replace(
        base,
        days=2,
        intervals=(
            Span(midnight - 60, midnight + 90),
            Span(midnight, midnight + 20, "essential"),
        ),
        tasks=(replace(a, due=midnight + 90),),
        maximum=60,
        cap=60,
    )
    assert generate(s).sessions[-1].start == midnight + 30
    s = replace(
        s,
        clock=datetime(2027, 1, 12, tzinfo=UTC),
        reservations=(Session(midnight - 60, midnight, "a", True),),
    )
    assert generate(s).sessions[0].start == midnight + 30


def test_mutants() -> None:
    p = generate(base)
    first, last = p.sessions
    for mutant in (
        replace(p, owner="other"),
        replace(p, sessions=()),
        replace(p, unknown=1),
        replace(p, sessions=(first, first)),
        replace(p, sessions=(last,)),
        replace(p, sessions=(replace(first, task="x"), last)),
        replace(p, sessions=(replace(first, end=X + 65), last)),
        replace(p, sessions=(replace(first, fixed=True), last)),
        replace(p, balances=()),
        replace(p, protected=()),
    ):
        with pytest.raises(Review):
            validate(base, mutant)

    def partial(block: Session) -> Proposal:
        n = block.end - block.start
        b = replace(
            p.balances[0], placed=n, outstanding=120 - n, reasons=("not placed",)
        )
        return replace(p, state="partial", balances=(b,), sessions=(block,))

    with pytest.raises(Review):
        validate(base, partial(first))
    with pytest.raises(Review):
        validate(
            replace(base, intervals=(Span(X, X + 60),)),
            replace(partial(replace(first, end=X + 50)), protected=()),
        )


def test_validator_bounds_and_order() -> None:
    p = generate(base)
    for bad in (
        replace(base, cap=100),
        replace(base, rest=11),
        replace(base, tasks=(replace(a, due=X + 129),)),
        replace(base, tasks=(replace(a, minutes=90),)),
        replace(base, intervals=()),
        replace(base, minimum=10, preferred=30, maximum=50),
    ):
        with pytest.raises(Review):
            validate(bad, p)
    s = replace(
        base,
        tasks=(
            replace(a, minutes=60),
            replace(a, key="b", minutes=60, requires=("a",)),
        ),
    )
    plan = generate(s)
    with pytest.raises(Review):
        validate(
            s,
            replace(
                plan,
                sessions=(
                    replace(plan.sessions[0], task="b"),
                    replace(plan.sessions[1], task="a"),
                ),
            ),
        )


def test_synthetic_day() -> None:
    s = replace(
        base,
        cap=180,
        maximum=60,
        tasks=(
            replace(a, minutes=60),
            replace(a, key="b", minutes=60, requires=("a",)),
            Task("c", "c", 50, X + 300),
        ),
        intervals=(
            *base.intervals,
            Span(X + 130, X + 240, "essential"),
            Span(X + 240, X + 300),
        ),
    )
    assert generate(s).sessions == (
        Session(X, X + 60, "a"),
        Session(X + 70, X + 130, "b"),
        Session(X + 250, X + 300, "c"),
    )


def pair(short: int = 40, long: int = 60) -> Snapshot:
    return replace(
        base,
        tasks=(replace(a, minutes=long), Task("b", "b", short, X + 130)),
        intervals=(Span(X, X + short), Span(X + short + 10, X + short + 10 + long)),
    )


def test_exchange_regression() -> None:
    s = pair()
    p = generate(s)
    assert p.sessions == (Session(X, X + 40, "b"), Session(X + 50, X + 110, "a"))
    assert sum(b.placed for b in p.balances) == 100
    assert all(b.outstanding == 0 for b in p.balances)
    validate(s, p)
    assert (
        p
        == generate(s)
        == generate(replace(s, tasks=s.tasks[::-1], intervals=s.intervals[::-1]))
    )


def test_enumerate_unequal_windows() -> None:
    # Independently enumerate both whole-task orders against the two windows.
    for u, delta in product(range(25, 51, 5), range(5, 25, 5)):
        v = u + delta
        feasible = [(x, y) for x, y in ((u, v), (v, u)) if x <= u and y <= v]
        assert feasible == [(u, v)]
        s = pair(u, v)
        p = generate(s)
        assert p.state == "complete"
        assert [r.task for r in p.sessions] == ["b", "a"]
        assert sum(b.placed for b in p.balances) == u + v


def test_exchange_deadline_and_priority() -> None:
    s = pair()
    early = replace(s.tasks[0], due=X + 40, priority=0)
    limited = replace(s, tasks=(early, s.tasks[1]))
    p = generate(limited)
    assert p.sessions[0] == Session(X, X + 40, "a")
    assert p.balances[0].placed == 40
    with pytest.raises(Review):
        validate(limited, generate(s))


def test_exchange_prerequisite_and_lock() -> None:
    s = pair()
    order = replace(
        s, tasks=(s.tasks[0], replace(s.tasks[1], assignment="a", requires=("a",)))
    )
    assert generate(order).sessions[0].task == "a"
    with pytest.raises(Review):
        validate(order, generate(s))
    for lock in (Session(X, X + 40, "a", True), Session(X + 50, X + 90, "b", True)):
        locked = replace(s, reservations=(lock,))
        assert lock in generate(locked).sessions
        with pytest.raises(Review):
            validate(locked, generate(s))


def test_exchange_cap_and_rest() -> None:
    s = pair()
    for cap in (80, 90):
        bounded = replace(s, cap=cap, maximum=60)
        p = generate(bounded)
        assert sum(b.placed for b in p.balances) == cap
        assert p.balances[1].placed == 40
        with pytest.raises(Review):
            validate(bounded, generate(s))
    longer = replace(s, rest=15)
    validate(longer, generate(longer))
    with pytest.raises(Review):
        validate(longer, generate(s))


def test_exchange_releases_followup() -> None:
    s = pair()
    follow = replace(a, key="c", requires=("a",), minutes=30, due=X + 170)
    s = replace(
        s, tasks=(*s.tasks, follow), intervals=(*s.intervals, Span(X + 120, X + 150))
    )
    assert generate(s).sessions[-1] == Session(X + 120, X + 150, "c")


def test_exploratory_two_window_quality() -> None:
    """Preserve the complete sweep without requiring known misses to persist."""
    original_misses = {(25, 50), (25, 55), (25, 60), (25, 65), (30, 60), (30, 65)}
    feasible = limited = original_count = 0
    for u, v, cap in product(range(25, 66, 5), range(25, 66, 5), (90, 105, 135)):
        if u >= v or u + 10 + v > 130:
            continue
        s = replace(pair(u, v), cap=cap)
        plan = generate(s)
        assert (
            plan
            == generate(s)
            == generate(replace(s, tasks=s.tasks[::-1], intervals=s.intervals[::-1]))
        )
        validate(s, plan)
        assert sum(b.placed + (b.outstanding or 0) for b in plan.balances) == u + v
        if u + v > cap:
            limited += 1
            assert plan.state == "partial"
            assert all(b.reasons for b in plan.balances if b.outstanding)
            assert sum(b.placed for b in plan.balances) <= cap
            continue

        feasible += 1
        # Independent witness: shorter task first, then the longer one.
        witness = Proposal(
            s.owner,
            (Session(X, X + u, "b"), Session(X + u + 10, X + u + 10 + v, "a")),
            (Balance("a", v, 0, v, 0, ()), Balance("b", u, 0, u, 0, ())),
            "complete",
            0,
            (),
            0,
            0,
        )
        validate(s, witness)
        if (u, v) in original_misses:
            original_count += 1
            assert plan.repairs >= 1
        assert plan.state == "complete"
        assert all(b.outstanding == 0 for b in plan.balances)
    assert (feasible, limited, original_count) == (85, 20, 17)


def test_consolidation_exact_and_bounded() -> None:
    s = pair(25, 50)
    p = generate(s)
    assert p.sessions == (Session(X, X + 25, "b"), Session(X + 35, X + 85, "a"))
    assert p.repairs == 1 and p.candidates <= 10
    assert p.state == "complete"
    validate(s, p)


def test_consolidation_respects_deadlines_dependencies_and_limits() -> None:
    s = pair(25, 50)
    one, two = s.tasks
    full = generate(s)
    for blocked in (
        replace(s, tasks=(replace(one, due=X + 60, priority=0), two)),
        replace(s, tasks=(one, replace(two, assignment="a", requires=("a",)))),
        replace(s, maximum=40, preferred=35),
        replace(s, cap=70, maximum=60),
        replace(s, reservations=(Session(X, X + 25, "a", True),)),
        replace(s, reservations=(Session(X + 35, X + 60, "a", True),)),
    ):
        p = generate(blocked)
        assert p.state == "partial" and p.repairs == 0
        assert all(r.task == "a" for r in p.sessions)
        assert all(r in p.sessions for r in blocked.reservations)
        with pytest.raises(Review):
            validate(blocked, full)


@pytest.mark.parametrize("kind", ["sleep", "essential", "break", "unavailable"])
def test_consolidation_protects_time(kind: str) -> None:
    s = pair(25, 50)
    blocked = replace(s, intervals=(*s.intervals, Span(X + 70, X + 85, kind)))
    p = generate(blocked)
    assert p.state == "partial" and p.repairs == 0
    assert p.sessions[-1].end <= X + 70
    with pytest.raises(Review):
        validate(blocked, replace(generate(s), protected=p.protected))


def test_consolidation_keeps_rest_before_lock() -> None:
    s = pair(25, 50)
    lock = Session(X + 90, X + 115, "c", True)
    blocked = replace(
        s,
        tasks=(*s.tasks, Task("c", "c", 25, X + 130)),
        reservations=(lock,),
        intervals=(*s.intervals, Span(lock.start, lock.end)),
    )
    p = generate(blocked)
    assert p.sessions[-1] == lock and p.sessions[-2].end <= lock.start - s.rest
    assert p.repairs == 0 and p.state == "partial"
    full = generate(s)
    invalid = replace(
        p,
        state="complete",
        sessions=(*full.sessions, lock),
        balances=(*full.balances, p.balances[-1]),
    )
    with pytest.raises(Review):
        validate(blocked, invalid)
