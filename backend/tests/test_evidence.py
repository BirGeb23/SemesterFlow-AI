import json

import pytest
from fastapi import HTTPException

from app.integrations import academic_mock as mock
from app.services import evidence as ev
from app.services.intake import prepare


def test_independent(monkeypatch: pytest.MonkeyPatch) -> None:
    b = prepare(
        b"  Model   report due 2028-04-08 4:00 PM UTC  \nCategory: Projects 25%"
    )
    raw = (
        mock.simulate(b)
        .replace(b"Model   report", b"Model report", 1)
        .replace(b'"25"', b'"25.00"')
    )
    monkeypatch.setattr(mock, "classify", lambda _: pytest.fail("Generator called"))
    a, w = ev.validate_output(b, raw)
    assert ev.assess(b[0], a) == ev.assess(b[1], w) == "equivalent"
    assert a.deadline and a.deadline.instant().hour == 16
    assert ev.span(b[0], a) == (2, b[0].end - 2)


@pytest.mark.parametrize(
    "field,value",
    [
        ("day", "2028-01-02"),
        ("clock", "04:00"),
        ("zone", "America/Chicago"),
        ("fold", 1),
        ("title", "Another"),
        ("kind", "milestone"),
        ("percent", "1"),
        ("line", 2),
        ("quote", "Report"),
    ],
)
def test_changed(field: str, value: object) -> None:
    b = prepare(b"Report due 2028-01-01 16:00 UTC")
    rows = json.loads(mock.simulate(b))
    target = (
        rows[0]["deadline"] if field in {"day", "clock", "zone", "fold"} else rows[0]
    )
    target[field] = value
    with pytest.raises(HTTPException):
        ev.validate_output(b, json.dumps(rows).encode())


@pytest.mark.parametrize(
    "source",
    [
        "Report available 2028-01-01 16:00 UTC",
        "Report due May 1",
        "Report due 2028-01-01",
        "Report due 2028-01-01 04:00 UTC",
        "Report due 2028-01-01 16:00 UTC unless canceled",
        "Report due 2028-01-01 16:00 UTC?",
        "Duration: Report due 2028-01-01 16:00 UTC",
    ],
)
def test_wrong_relation(source: str) -> None:
    b = prepare(source.encode())
    rows = json.loads(mock.simulate(prepare(b"Report due 2028-01-01 16:00 UTC")))
    rows[0]["quote"] = source
    with pytest.raises(HTTPException):
        ev.validate_output(b, json.dumps(rows).encode())


def test_units() -> None:
    blocks = prepare(b"Assignment: A 12%\nDuration: exam 45 minutes")
    raw = mock.simulate(blocks)
    for change in [
        raw.replace(b"12%", b"12 minutes"),
        raw.replace(b'"weight"', b'"category"'),
        raw.replace(b"45 minutes", b"45 hours", 1),
    ]:
        with pytest.raises(HTTPException):
            ev.validate_output(blocks, change)
