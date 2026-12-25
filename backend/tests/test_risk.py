from dataclasses import replace
from datetime import timedelta

import pytest
from test_schedule_engine import X, a, base

from app.scheduling.engine import generate
from app.scheduling.model import Session, Span
from app.scheduling.risk import assess, urgency


def test_lab_and_project_share_hours() -> None:
    lab = replace(a, minutes=240, due=X + 360)
    project = replace(lab, key="project")
    s = replace(
        base,
        tasks=(lab, project),
        intervals=(Span(X, X + 360), Span(X, X + 60)),
        cap=480,
    )
    report = assess(s)
    assert report["minimum_shortage"] == report["overall_shortage"] == 120
    assert report["urgency"] == "critical"
    assert report == assess(
        replace(s, tasks=s.tasks[::-1], intervals=s.intervals[::-1])
    )
    report = assess(
        replace(s, tasks=(lab, project, replace(lab, key="exam", minutes=None)))
    )
    assert report["minimum_shortage"] == 120 and report["unknown"] == 1


def test_reading_and_exam_prefix() -> None:
    reading = replace(a, minutes=90, due=X + 60)
    exam = replace(a, key="exam", due=X + 240)
    r = assess(replace(base, tasks=(reading, exam), intervals=(Span(X, X + 240),)))
    assert r["minimum_shortage"] == 30 and r["overall_shortage"] == 0
    assert r["evidence"] == ["deadline_shortage"]


@pytest.mark.parametrize(
    ("margin", "level"),
    [
        (24, "high"),
        (25, "moderate"),
        (26, "moderate"),
        (49, "moderate"),
        (50, "low"),
        (51, "low"),
    ],
)
def test_threshold(margin: int, level: str) -> None:
    assert urgency(base, margin, True) == level
    assert urgency(replace(base, preferred=25), margin, True) == (
        "high" if margin < 25 else "low"
    )
    assert urgency(base, margin, False) != "low"


def test_fit_requires_witness() -> None:
    s = replace(base, tasks=(replace(a, minutes=60),))
    p = generate(s)
    assert assess(s)["urgency"] == "review"
    assert assess(s, (s, p))["urgency"] == "low"
    assert assess(replace(s, revision=2), (s, p))["plan_status"] == "stale"
    later = replace(s, clock=s.clock + timedelta(hours=1))
    assert "verified_fit" not in assess(later, (s, p))["evidence"]


def test_running_and_elapsed() -> None:
    block = Session(X, X + 60, "a", True)
    s = replace(
        base,
        clock=base.clock + timedelta(minutes=80, seconds=30),
        tasks=(replace(a, minutes=100),),
        reservations=(block,),
        cap=120,
    )
    row = assess(s)["deadlines"][0]
    assert (row["credit"], row["capacity"], row["shortage"]) == (40, 60, 0)
    later = replace(s, clock=s.clock + timedelta(minutes=40))
    assert assess(later)["minimum_shortage"] == 40
    assert assess(replace(s, reservations=(block, block)))["capacity"] is None
