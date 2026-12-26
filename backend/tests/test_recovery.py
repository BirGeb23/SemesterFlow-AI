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
