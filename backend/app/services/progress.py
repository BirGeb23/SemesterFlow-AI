from collections import defaultdict
from uuid import UUID

from app.db.academic import subtasks, work_logs
from app.repositories.academic import Records, Row, conflict, now, public
from app.services.workload import remaining


def balance(row: Row, logs: list[Row]) -> Row:
    actual = sum(log["actual_minutes"] for log in logs)
    left = remaining(
        row["initial_estimate_minutes"],
        row["remaining_estimate_minutes"],
        actual,
        row["baseline_actual_minutes"],
        bool(row["completed_at"]),
    )
    return dict(
        actual_minutes=actual,
        known_minutes=left if left is not None else 0,
        unknown_count=int(left is None),
    )


def views(repo: Records, rows: list[Row]) -> list[Row]:
    grouped: dict[UUID, list[Row]] = defaultdict(list)
    for log in repo.rows(work_logs):
        grouped[log["assignment_id"]].append(public(log))
    graph = repo.dependencies()
    children: dict[UUID, list[Row]] = defaultdict(list)
    by_step: dict[UUID, list[Row]] = defaultdict(list)
    for history in grouped.values():
        for entry in history:
            by_step[entry["subtask_id"]].append(entry)
    for step in repo.rows(subtasks):
        sid = step["id"]
        children[step["assignment_id"]].append(
            public(step)
            | balance(step, by_step[sid])
            | {"prerequisites": sorted(graph.get(sid, set()))}
        )
    results = []
    for row in rows:
        logs = grouped[row["id"]]
        view = public(row) | balance(row, logs)
        steps = sorted(children[row["id"]], key=lambda s: (s["display_order"], s["id"]))
        if row["estimate_mode"] == "steps" and not row["completed_at"]:
            active = [s for s in steps if not s["archived_at"]]
            view["known_minutes"] = sum(s["known_minutes"] for s in active)
            view["unknown_count"] = sum(s["unknown_count"] for s in active)
            view["review_required"] = all(s["completed_at"] for s in active)
        results.append(dict(view, logs=logs, subtasks=steps))
    return results


def transition(row: Row, values: Row, logs: list[Row]) -> None:
    if "completed" in values:
        complete = values.pop("completed")
        if complete == bool(row["completed_at"]):
            raise conflict("Already in that state.")
        if not complete and "remaining_estimate_minutes" not in values:
            raise conflict("Confirm a new remaining estimate before reopening.")
        values["completed_at"] = now() if complete else None
    if "remaining_estimate_minutes" in values:
        if values.get("completed_at", row["completed_at"]):
            raise conflict("Reopen before changing remaining effort.")
        values["baseline_actual_minutes"] = sum(log["actual_minutes"] for log in logs)
        values["baseline_sequence"] = max((log["sequence"] for log in logs), default=0)
