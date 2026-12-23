from dataclasses import replace
from datetime import UTC, date, datetime, time

import pytest

from app.scheduling.calendar import boundaries, expand, minute, windows
from app.scheduling.model import Review, Rule, Snapshot, Span

BASE = Snapshot("owner", 0, None, datetime(2027, 1, 11, 8, tzinfo=UTC), "UTC", 1, ())


def test_union() -> None:
    assert windows(
        (Span(0, 120), Span(60, 180), Span(60, 90, "sleep"), Span(75, 105, "break")),
        (0, 180),
    ) == [Span(0, 60), Span(105, 180)]
    assert minute(BASE.clock.replace(microsecond=1), True) == minute(BASE.clock) + 1
    assert windows((), (0, 1440)) == []


def test_carry() -> None:
    sun = date(2027, 1, 10)
    r = Rule(6, time(23), time(7), True, "UTC", sun, sun, "sleep")
    s = replace(
        BASE,
        rules=(
            r,
            replace(
                r,
                weekday=0,
                start=time(11, 30),
                end=time(14, 30),
                overnight=False,
                zone="Asia/Kolkata",
                until=None,
                kind="available",
            ),
        ),
    )
    start = boundaries(s)[0]
    assert windows(expand(s), boundaries(s)) == [Span(start + 420, start + 540)]


@pytest.mark.parametrize("month,day,hours,bad", [(3, 14, 3, 2), (11, 7, 5, 1)])
def test_dst(month: int, day: int, hours: int, bad: int) -> None:
    d = date(2027, month, day)
    r = Rule(6, time(), time(4), False, "America/New_York", d, None, "available")
    s = replace(
        BASE, clock=datetime(2027, month, day, 8, tzinfo=UTC), rules=(r,), zone=r.zone
    )
    w = expand(s)[0]
    assert w.end - w.start == 60 * hours
    with pytest.raises(Review):
        expand(replace(s, rules=(replace(r, start=time(bad, 30), kind="essential"),)))


def test_freeze() -> None:
    from dataclasses import FrozenInstanceError

    from app.scheduling.snapshot import freeze

    parent = dict(
        id="a",
        course_id="c",
        completed_at=None,
        archived_at=None,
        estimate_mode="steps",
        priority="normal",
        due_at=None,
        pending_due_date=None,
        title="private",
    )
    leaf = dict(
        id="s", archived_at=None, completed_at=None, known_minutes=0, unknown_count=1
    )
    data = dict(
        me=dict(id="u", timezone="UTC"),
        terms=[dict(id="t", archived_at=None)],
        courses=[dict(id="c", term_id="t", archived_at=None)],
        availability=dict(revision=1, rules=[]),
        commitments=[],
        assignments=[
            dict(parent, subtasks=[leaf]),
            dict(parent, archived_at=True),
            dict(parent, completed_at=True),
        ],
    )
    s = freeze(
        data,
        dict(
            minimum_session_minutes=25,
            preferred_session_minutes=50,
            maximum_session_minutes=90,
            break_minutes=10,
            daily_limit_minutes=240,
        ),
        BASE.clock,
        7,
        None,
        (),
    )
    assert len(s.tasks) == 1 and s.tasks[0].minutes is None and "private" not in repr(s)
    with pytest.raises(FrozenInstanceError):
        s.days = 5  # type: ignore[misc]
