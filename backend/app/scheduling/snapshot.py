"""Convert a Phase 3 workspace snapshot to minimal inputs, without titles."""

from datetime import datetime
from typing import Any

from app.scheduling.calendar import minute
from app.scheduling.model import Review, Rule, Session, Snapshot, Span, Task


def freeze(
    data: dict[str, Any],
    prefs: dict[str, int],
    clock: datetime,
    days: int,
    base: str | None,
    reservations: tuple[Session, ...],
) -> Snapshot:
    terms = {r["id"] for r in data["terms"] if not r["archived_at"]}
    courses = {
        r["id"]
        for r in data["courses"]
        if not r["archived_at"] and r["term_id"] in terms
    }
    tasks = []
    for a in data["assignments"]:
        if a["course_id"] not in courses or a["completed_at"] or a["archived_at"]:
            continue
        leaves = [x for x in a["subtasks"] if not x["archived_at"]]
        done = {x["id"] for x in leaves if x["completed_at"]}
        for t in (
            [a] if a["estimate_mode"] == "whole" or a.get("review_required") else leaves
        ):
            if t["completed_at"]:
                continue
            tasks.append(
                Task(
                    str(t["id"]),
                    str(a["id"]),
                    None if t["unknown_count"] else t["known_minutes"],
                    minute(a["due_at"]) if a["due_at"] else None,
                    {"high": 0, "normal": 1, "low": 2}[a["priority"]],
                    tuple(
                        sorted(
                            str(k) for k in t.get("prerequisites", []) if k not in done
                        )
                    ),
                    bool(a["pending_due_date"]),
                    bool(a.get("review_required")),
                )
            )
    rules = tuple(
        Rule(
            r["weekday"],
            r["local_start"],
            r["local_end"],
            r["ends_next_day"],
            r["zone"],
            r["effective_from"],
            r["effective_until"],
            r["kind"],
        )
        for r in data["availability"]["rules"]
    )
    events = tuple(
        sorted(
            Span(minute(e["starts_at"]), minute(e["ends_at"], True), e["kind"])
            for e in data["commitments"]
        )
    )
    if (
        len(tasks) > 100
        or len(events) > 512
        or len(rules) > 128
        or len(reservations) > 512
    ):
        raise Review("Reduce the number of active records before generating.")
    return Snapshot(
        str(data["me"]["id"]),
        data["availability"]["revision"],
        base,
        clock,
        data["me"]["timezone"],
        days,
        tuple(sorted(tasks, key=lambda t: t.key)),
        tuple(sorted(rules, key=str)),
        events,
        tuple(sorted(reservations)),
        prefs["minimum_session_minutes"],
        prefs["preferred_session_minutes"],
        prefs["maximum_session_minutes"],
        prefs["break_minutes"],
        prefs["daily_limit_minutes"],
    )
