"""Resolve original wall times before performing half-open UTC interval arithmetic."""

from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.scheduling.model import Review, Snapshot, Span


def minute(dt: datetime, up: bool = False) -> int:
    if not dt.tzinfo:
        raise Review("Choose an explicit time zone.")
    instant = dt.astimezone(UTC)
    elapsed = instant - datetime(1970, 1, 1, tzinfo=UTC)
    return (
        elapsed.days * 1440
        + elapsed.seconds // 60
        + int(up and bool(elapsed.seconds % 60 or elapsed.microseconds))
    )


def instant(m: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(minutes=m)


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ValueError, ZoneInfoNotFoundError):
        raise Review("Correct the IANA time zone.") from None


def resolve(day: date, clock: time, tz: ZoneInfo) -> datetime:
    local = datetime.combine(day, clock)
    choices = {local.replace(tzinfo=tz, fold=f).astimezone(UTC) for f in (0, 1)}
    valid = [t for t in choices if t.astimezone(tz).replace(tzinfo=None) == local]
    if len(valid) != 1:
        raise Review(f"Correct the repeated or missing local time {local} in {tz.key}.")
    return valid[0]


def boundaries(s: Snapshot) -> tuple[int, ...]:
    if not (
        1 <= s.days <= 14
        and 1 <= s.minimum <= s.preferred <= s.maximum <= s.cap <= 1440
        and 1 <= s.rest <= 1440
    ):
        raise Review("Check horizon and study preferences.")
    tz = zone(s.zone)
    first = s.clock.astimezone(tz).date()
    return tuple(
        minute(resolve(first + timedelta(days=i), time(), tz))
        for i in range(s.days + 1)
    )


def expand(s: Snapshot) -> tuple[Span, ...]:
    bounds = boundaries(s)
    low, high = bounds[0] - s.rest, bounds[-1]
    spans = list(s.intervals)
    for r in s.rules:
        tz = zone(r.zone)
        day = instant(low).astimezone(tz).date() - timedelta(days=1)
        last = instant(high - 1).astimezone(tz).date()
        day += timedelta(days=(r.weekday - day.weekday()) % 7)
        while day <= last:
            if r.since <= day and (not r.until or day <= r.until):
                free = r.kind == "available"
                start = minute(resolve(day, r.start, tz), free)
                end = minute(
                    resolve(day + timedelta(days=int(r.overnight)), r.end, tz), not free
                )
                if end > start:
                    spans.append(Span(start, end, r.kind))
            day += timedelta(days=7)
    return tuple(sorted(x for x in spans if x.start < high and low < x.end))


def union(items: Iterable[Span]) -> list[Span]:
    result: list[Span] = []
    for item in sorted(items):
        if result and result[-1].end >= item.start:
            result[-1] = Span(result[-1].start, max(result[-1].end, item.end))
        else:
            result.append(Span(item.start, item.end))
    return result


def windows(spans: tuple[Span, ...], bounds: tuple[int, ...]) -> list[Span]:
    free = union(x for x in spans if x.kind == "available")
    blocks = union(x for x in spans if x.kind != "available")
    result = []
    for start, end in zip(bounds, bounds[1:], strict=False):
        for w in free:
            a, b = max(start, w.start), min(end, w.end)
            if a >= b:
                continue
            for block in blocks:
                if block.start >= b:
                    break
                if block.end <= a:
                    continue
                if a < block.start:
                    result.append(Span(a, block.start))
                a = max(a, block.end)
            if a < b:
                result.append(Span(a, b))
    return result
