"""Independent tiny calendar search plus Phase 4 witness replay."""

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from itertools import product

import pytest
from test_schedule_engine import X, a, base, pair

from app.scheduling.model import Balance, Proposal, Rule, Session, Span, Task
from app.scheduling.risk import assess


def oracle(x: int, y: int, cap: int, blocked: int, fixed: bool) -> tuple[int, int]:
    """Six one-minute cells, A due after 3, B after 6. Rest one, length 1–3."""
    best_a = best_total = 0
    for labels in product("ab.", repeat=6):
        if fixed and labels[0] != "a":
            continue
        if labels[blocked] != "." or "a" in labels[3:]:
            continue
        line = "".join(labels)
        if "ab" in line or "ba" in line or "bbbb" in line:
            continue
        na, nb = line.count("a"), line.count("b")
        if na > x or nb > y or na + nb > cap:
            continue
        best_a = max(na, best_a)
        best_total = max(na + nb, best_total)
    return x - best_a, x + y - best_total


def test_oracle() -> None:
    for x, y, cap, blocked, fixed in product(
        (1, 3, 5), (1, 2, 4), (3, 6), (1, 4), (False, True)
    ):
        s = replace(
            base,
            minimum=1,
            preferred=2,
            maximum=3,
            rest=1,
            cap=cap,
            tasks=(Task("a", "a", x, X + 3), Task("b", "b", y, X + 6)),
            intervals=(
                Span(X, X + 6),
                Span(X + 1, X + 4),
                Span(X + blocked, X + blocked + 1, "break"),
            ),
            reservations=(Session(X, X + 1, "a", True),) if fixed else (),
        )
        r = assess(s)
        rows = r["deadlines"]
        bounds = oracle(x, y, cap, blocked, fixed)
        assert len(rows) == 2
        for i, row in enumerate(rows):
            assert 0 <= row["shortage"] <= bounds[i]
            assert row["known"] == row["residual"] + row["credit"]
            assert row["capacity"] == min(
                cap, (3 - int(blocked < 3)) if i == 0 else 5
            ) - int(fixed)
        assert r["minimum_shortage"] == max(
            max(0, x - min(cap, 3 - int(blocked < 3))), max(0, x + y - min(cap, 5))
        )


def test_all_witnesses_and_historical_gaps() -> None:
    counts = [0, 0, 0]
    for u, v, cap in product(range(25, 66, 5), range(25, 66, 5), (90, 105, 135)):
        if u >= v or u + 10 + v > 130:
            continue
        s = replace(pair(u, v), cap=cap)
        report = assess(s)
        assert report["minimum_shortage"] == max(0, u + v - cap)
        if cap < u + v:
            counts[1] += 1
            continue
        full = Proposal(
            s.owner,
            (Session(X, X + u, "b"), Session(X + u + 10, X + u + 10 + v, "a")),
            (Balance("a", v, 0, v, 0, ()), Balance("b", u, 0, u, 0, ())),
            "complete",
            0,
            (),
            0,
            0,
        )
        assert assess(s, (s, full))["evidence"] == ["verified_fit"]
        counts[0] += 1
        if (u, v) in {(25, 50), (25, 55), (25, 60), (25, 65), (30, 60), (30, 65)}:
            old = replace(
                full,
                state="partial",
                sessions=(Session(X, X + u, "a"), Session(X + u + 10, X + 10 + v, "a")),
                balances=(full.balances[0], Balance("b", u, 0, 0, u, ("not placed",))),
            )
            gap = assess(s, (s, old))
            assert gap["evidence"] == ["heuristic_gap", "undetermined"]
            assert gap["minimum_shortage"] == 0
            counts[2] += 1
    assert counts == [85, 20, 17]


def test_coverage_rounding_and_overlap() -> None:
    assert assess(replace(base, intervals=()))["coverage"] == "missing_availability"
    assert (
        assess(replace(base, intervals=(Span(X + 1440, X + 1500),)))["coverage"]
        == "outside_coverage"
    )
    blocked = replace(base, intervals=(*base.intervals, Span(X, X + 131, "sleep")))
    assert assess(blocked)["coverage"] == "zero"
    assert assess(blocked)["minimum_shortage"] == 120
    s = replace(
        base,
        clock=base.clock + timedelta(hours=1, seconds=59),
        intervals=(
            Span(X, X + 130),
            Span(X + 30, X + 130),
            Span(X + 60, X + 67, "essential"),
            Span(X + 63, X + 70, "unavailable"),
        ),
    )
    assert assess(s)["capacity"] == 120 and assess(s)["minimum_shortage"] == 0


def test_uncertainty_and_range() -> None:
    s = replace(
        base,
        tasks=(
            replace(a, minutes=None),
            Task("b", "a", 180, X + 130, requires=("a",)),
            Task("c", "c", 40, X - 61),
            Task("d", "d", 30, None, pending_date=True),
            Task("e", "e", 20, X + 900),
            Task("f", "f", 55, X + 901),
        ),
    )
    r = assess(s, exhausted=frozenset({"a"}))
    assert set(r["reasons"]) == {
        "overdue",
        "exhausted_estimate",
        "unknown_prerequisite",
        "confirm_time",
        "beyond_horizon",
    }
    assert r["in_range_known"] == 200 and r["minimum_shortage"] == 80
    assert r["urgency"] == "critical" and "verified_fit" not in r["evidence"]


@pytest.mark.parametrize(
    ("month", "day", "hour", "duration", "bad"),
    [(3, 14, 5, 180, 2), (11, 7, 4, 300, 1)],
)
def test_risk_dst(month: int, day: int, hour: int, duration: int, bad: int) -> None:
    d = date(2027, month, day)
    rule = Rule(6, time(), time(4), False, "America/New_York", d, None, "available")
    s = replace(
        base,
        clock=datetime(2027, month, day, hour, tzinfo=UTC),
        zone=rule.zone,
        intervals=(),
        rules=(rule,),
        cap=480,
    )
    assert assess(s)["capacity"] == duration
    r = assess(
        replace(s, rules=(rule, replace(rule, kind="essential", start=time(bad, 30))))
    )
    assert r["capacity"] is None and r["coverage"] == "ambiguous_time"
