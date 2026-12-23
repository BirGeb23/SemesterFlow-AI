"""Flag intersections without merging intervals or computing capacity."""

from datetime import date, datetime, timedelta
from itertools import combinations
from typing import Any
from zoneinfo import ZoneInfo

Row = dict[str, Any]


def between(r: Row) -> tuple[int, int]:
    return r["effective_from"].toordinal(), (
        r["effective_until"] or date.max
    ).toordinal()


def intersects(a: Row, b: Row) -> bool:
    low, high = between(a)
    start, stop = between(b)
    for shift in (-1, 0, 1):
        if (a["weekday"] + shift) % 7 != b["weekday"]:
            continue
        day = max(low, start - shift)
        first = day + (a["weekday"] - (day - 1)) % 7
        if first > min(high, stop - shift):
            continue
        if shift == 0:
            return bool(
                (b["ends_next_day"] or a["local_start"] < b["local_end"])
                and (a["ends_next_day"] or b["local_start"] < a["local_end"])
            )
        early, late = (a, b) if shift == 1 else (b, a)
        return bool(early["ends_next_day"] and early["local_end"] > late["local_start"])
    return False


def touches(rule: Row, event: Row) -> bool:
    zone = ZoneInfo(rule["zone"])
    start = event["starts_at"].astimezone(zone).replace(tzinfo=None)
    end = event["ends_at"].astimezone(zone).replace(tzinfo=None)
    low, high = between(rule)
    day = max(low, start.toordinal() - 1)
    day += (rule["weekday"] - (day - 1)) % 7
    while day <= min(high, end.toordinal()):
        d = date.fromordinal(day)
        left = datetime.combine(d, rule["local_start"])
        right = datetime.combine(d, rule["local_end"])
        if rule["ends_next_day"]:
            right = right + timedelta(days=1) if d != date.max else datetime.max
        if left < end and start < right:
            return True
        day += 7
    return False


def warnings(rules: list[Row], events: list[Row]) -> list[str]:
    result = set()
    if not any(r["kind"] == "available" for r in rules):
        result.add("Add weekly availability. Unspecified time is not assumed free.")
    for a, b in combinations(rules, 2):
        if a["zone"] != b["zone"]:
            result.add("Review rules in different time zones for possible conflicts.")
        elif intersects(a, b):
            result.add(f"Weekly overlap between {a['kind']} and {b['kind']}.")
    for r in rules:
        for event in events:
            if touches(r, event):
                result.add(f"Dated {event['kind']} overlaps weekly {r['kind']}.")
    chronological = sorted(events, key=lambda e: e["starts_at"])
    if any(
        a["ends_at"] > b["starts_at"]
        for a, b in zip(chronological, chronological[1:], strict=False)
    ):
        result.add("Dated commitments overlap.")
    return sorted(result)
