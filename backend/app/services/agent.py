"""Pure projections from one authenticated planning snapshot."""

from bisect import bisect_right
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic
from typing import Any
from uuid import UUID

from app.scheduling.calendar import boundaries, expand, instant, minute, union, windows
from app.scheduling.engine import open_gaps
from app.scheduling.model import Snapshot
from app.schemas import agent as a

type Row = dict[str, Any]


@dataclass(frozen=True)
class Context:
    data: Row
    snapshot: Snapshot
    risk: Row


class Denied(Exception):
    pass


def active(data: Row) -> tuple[list[Row], list[Row]]:
    terms = {t["id"] for t in data["terms"] if not t["archived_at"]}
    courses = [
        c for c in data["courses"] if c["term_id"] in terms and not c["archived_at"]
    ]
    ids = {c["id"] for c in courses}
    return courses, [
        x
        for x in data["assignments"]
        if x["course_id"] in ids and not x["completed_at"] and not x["archived_at"]
    ]


def page(rows: list[Row], args: a.Page) -> Row:
    stop = args.offset + args.limit
    return dict(
        total=len(rows),
        offset=args.offset,
        next_offset=stop if stop < len(rows) else None,
        items=rows[args.offset : stop],
    )


def records(ctx: Context, params: a.Strict) -> Row:
    args = a.Records.model_validate(params)
    courses, tasks = active(ctx.data)
    if args.course_id:
        courses = [c for c in courses if str(c["id"]) == args.course_id]
        if not courses:
            raise Denied
        tasks = [x for x in tasks if x["course_id"] == courses[0]["id"]]
    if args.assignment_id:
        tasks = [x for x in tasks if str(x["id"]) == args.assignment_id]
        if not tasks:
            raise Denied
        courses = [c for c in courses if c["id"] == tasks[0]["course_id"]]
    items: list[Row] = []

    def add(kind: str, row: Row, parent: UUID | None) -> None:
        if not args.kind or kind == args.kind:
            items.append(
                dict(kind=kind, id=row["id"], parent=parent, title=row["title"])
            )

    for c in courses:
        add("course", c, None)
    for x in tasks:
        add("assignment", x, x["course_id"])
        for t in x["subtasks"]:
            if not t["archived_at"] and not t["completed_at"]:
                add("subtask", t, x["id"])
    return page(sorted(items, key=lambda r: (r["kind"], r["id"])), args)


def deadlines(ctx: Context, params: a.Strict) -> Row:
    s = ctx.snapshot
    end = instant(boundaries(s)[-1])
    items = []
    for x in active(ctx.data)[1]:
        due = x["due_at"]
        if due and due > end:
            continue
        status = (
            "unresolved" if not due else "overdue" if due <= s.clock else "upcoming"
        )
        items.append(
            dict(
                id=x["id"],
                title=x["title"],
                status=status,
                due_at=due,
                zone=x["due_zone"],
                pending_date=x["pending_due_date"],
            )
        )
    items.sort(key=lambda r: (r["due_at"] is None, r["due_at"], r["id"]))
    return page(items, a.Page.model_validate(params))


def available(ctx: Context, params: a.Strict) -> Row:
    s = ctx.snapshot
    result: Row = dict(
        coverage=ctx.risk["coverage"],
        upper_bound=ctx.risk["capacity"],
        longest_session=None,
        declared_minutes=None,
        required_break=s.rest,
    )
    if result["upper_bound"] is None:
        return result
    bounds = boundaries(s)
    spans = expand(s)
    now = minute(s.clock)
    result["declared_minutes"] = sum(
        max(0, min(w.end, bounds[-1]) - max(w.start, now))
        for w in union(w for w in spans if w.kind == "available")
    )
    used: Counter[int] = Counter()
    for r in s.reservations:
        used[bisect_right(bounds, r.start) - 1] += r.end - r.start
    gaps = open_gaps(
        s,
        minute(s.clock, True) + 10,
        bounds,
        union(t for t in spans if t.kind in ("essential", "unavailable")),
        windows(spans, bounds),
        [r for r in s.reservations if r.end <= now],
        [r for r in s.reservations if r.end > now],
        used,
    )
    result["longest_session"] = max(
        (
            min(
                s.maximum,
                g.end - g.start,
                s.cap - used[bisect_right(bounds, g.start) - 1],
            )
            for g in gaps
        ),
        default=0,
    )
    return result


def workload(ctx: Context, params: a.Strict) -> Row:
    return {k: ctx.risk[k] for k in a.Work.model_fields}


def risk(ctx: Context, params: a.Strict) -> Row:
    return {k: ctx.risk[k] for k in a.Risk.model_fields}


REGISTRY: dict[str, tuple[Callable[[Context, a.Strict], Row], type[a.Strict]]] = {
    "get_academic_records": (records, a.Academic),
    "get_upcoming_deadlines": (deadlines, a.Deadlines),
    "get_available_time": (available, a.Available),
    "get_remaining_workload": (workload, a.Work),
    "get_deadline_risks": (risk, a.Risk),
}


def dispatch(ctx: Context, call: a.Call) -> a.Answer:
    start = monotonic()
    project, schema = REGISTRY[call.name]
    value = schema.model_validate(project(ctx, call.parameters()))
    answer = a.Answer.model_validate(dict(id=call.id, name=call.name, result=value))
    if len(answer.model_dump_json().encode()) > 16384:
        raise OverflowError
    if monotonic() - start > 1:
        raise TimeoutError
    return answer
