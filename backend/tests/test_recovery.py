from dataclasses import replace
from itertools import product

import pytest
from test_schedule_engine import X, a, base

from app.scheduling.model import Review, Session, Span, Task
from app.scheduling.recovery import compare, movement, rank
from app.scheduling.risk import assess


def test_split_and_merge() -> None:
    a = (Session(0, 60, "a"),)
    b = (Session(0, 25, "a"), Session(35, 70, "a"))
    for old, new in ((a, b), (b, a)):
        assert movement(old, new, 5) == dict(
            unchanged=0, retained=45, moved=10, added=0, removed=0
        )


def test_tradeoff() -> None:
    a = dict(
        prefixes=[0, 40], gap=40, unchanged=0, retained=0, moved=50, strategy="deadline"
    )
    assert rank(a) < rank(dict(a, prefixes=[10, 10], gap=10))
    assert rank(dict(a, unchanged=1)) < rank(a)


def test_stability() -> None:
    s = replace(base, tasks=(replace(a, minutes=60), Task("b", "b", 60, X + 130)))
    old = (Session(X + 70, X + 130, "a"),)
    choices = compare(s, old, assess(s))
    assert len(choices) == 2 and choices[0][0]["unchanged"] == 1
    assert all(not r.fixed for _, p in choices for r in p.sessions)
    assert len(compare(base, (), assess(base))) == 1
    with pytest.raises(Review):
        compare(s, (Session(X + 1500, X + 1560, "a"),), assess(s))
    assert not compare(replace(base, tasks=()), (), assess(replace(base, tasks=())))


def test_project() -> None:
    s = replace(
        base,
        tasks=(replace(a, minutes=240, due=X + 190),),
        intervals=(Span(X, X + 90), Span(X + 100, X + 190)),
    )
    r = assess(s)
    m = compare(s, (), r)[0][0]
    assert m["gap"] == r["minimum_shortage"] == 60 and m["placed"] == 180
    with pytest.raises(Review):
        compare(s, (), dict(r, minimum_shortage=61))


def test_minute_search() -> None:
    for x, y, cap, block, lock in product(
        (1, 2, 3), (1, 2, 3), (3, 6), (2, 4), (False, True)
    ):
        s = replace(
            base,
            minimum=1,
            preferred=2,
            maximum=3,
            rest=1,
            cap=cap,
            tasks=(Task("a", "a", x, X + 3), Task("b", "a", y, X + 6, requires=("a",))),
            reservations=(Session(X, X + 1, "a", True),) if lock else (),
            intervals=(Span(X, X + 6), Span(X + block, X + block + 1, "break")),
        )
        valid = set()
        for line in product(".ab", repeat=6):
            word = "".join(line)
            if line[block] != "." or (lock and line[0] != "a") or "a" in line[3:]:
                continue
            if "ab" in word or "ba" in word or word.count(".") < 6 - cap:
                continue
            if word.count("a") > x or word.count("b") > y:
                continue
            if "b" in word and (
                word.count("a") != x or word.rfind("a") > word.index("b")
            ):
                continue
            valid.add(word)
        risk = assess(s)
        choices = compare(s, (), risk)
        assert choices == compare(s, (), risk)
        assert risk["minimum_shortage"] <= min(x + y - 6 + w.count(".") for w in valid)
        for m, p in choices:
            cells = ["."] * 6
            for b in p.sessions:
                for i in range(b.start - X, b.end - X):
                    assert cells[i] == "."
                    cells[i] = b.task
            assert "".join(cells) in valid
            assert m["fixed"] == int(lock)
            assert m["placed"] + m["fixed"] + m["gap"] == x + y


def test_existing_populations() -> None:
    from test_schedule_engine import pair

    full = limited = replayed = 0
    for u, v, c in product(range(25, 66, 5), range(25, 66, 5), (90, 105, 135)):
        if u >= v or u + 10 + v > 130:
            continue
        s = replace(pair(u, v), cap=c)
        old = (Session(X, X + u, "a"), Session(X + u + 10, X + 10 + v, "a"))
        risk = assess(s)
        options = compare(s, old, risk)
        if c < u + v:
            limited += 1
            assert risk["minimum_shortage"] == u + v - c
        else:
            full += 1
            assert any(p.state == "complete" for _, p in options)
            if (u, v) in {(25, 50), (25, 55), (25, 60), (25, 65), (30, 60), (30, 65)}:
                replayed += 1
                assert risk["minimum_shortage"] == 0
    assert (full, limited, replayed) == (85, 20, 17)


def test_unknown_and_deadline() -> None:
    s = replace(
        base,
        tasks=(
            replace(a, minutes=90, due=X + 60),
            Task("b", "b", None, X + 130),
            Task("c", "c", 25, X - 65),
        ),
    )
    risk = assess(s)
    stats, p = compare(s, (), risk)[0]
    assert stats["gap"] == risk["minimum_shortage"] == 30
    assert p.unknown == 1 and stats["partial"]
    assert "passed deadline" in p.balances[2].reasons


def test_prerequisite_and_running() -> None:
    s = replace(
        base,
        tasks=(replace(a, minutes=60), Task("b", "a", 60, X + 130, requires=("a",))),
    )
    for _, p in compare(s, (Session(X, X + 60, "b"),), assess(s)):
        assert [b.task for b in p.sessions] == ["a", "b"]
    from datetime import timedelta

    s = replace(
        base,
        tasks=(replace(a, minutes=100),),
        reservations=(Session(X, X + 60, "a", True),),
        clock=base.clock + timedelta(minutes=80, seconds=30),
    )
    m = compare(s, (), assess(s))[0][0]
    assert (m["fixed"], m["placed"], m["gap"]) == (40, 60, 0)


def test_real_deadline_tradeoff() -> None:
    s = replace(
        base,
        tasks=(Task("a", "a", 25, X + 30), Task("b", "b", 60, X + 65)),
        intervals=(Span(X, X + 30), Span(X + 40, X + 65)),
    )
    old = (Session(X, X + 30, "b"),)
    options = compare(s, old, assess(s))
    assert [(m["strategy"], m["prefixes"]) for m, p in options] == [
        ("deadlines", [0, 35]),
        ("routine", [25, 30]),
    ]
    for m, p in options:
        slots = {(b.task, i) for b in p.sessions for i in range(b.start, b.end)}
        previous = {("b", i) for i in range(X, X + 30)}
        assert m["retained"] == len(previous & slots)
        assert m["moved"] == min(
            len(previous - slots), len({x for x in slots - previous if x[0] == "b"})
        )
