from collections import defaultdict
from uuid import UUID

from app.db.academic import work_logs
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
    results = []
    for row in rows:
        logs = grouped[row["id"]]
        view = public(row) | balance(row, logs)
        results.append(dict(view, logs=logs))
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
