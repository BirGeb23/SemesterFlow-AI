"""Deterministic, read-only deadline evidence. No wall-clock or storage access."""

from collections import defaultdict
from dataclasses import replace
from datetime import timedelta
from typing import Any

from .calendar import boundaries, instant, minute, zone
from .capacity import ledger
from .model import Proposal, Review, Snapshot, Task
from .validator import validate

Row = dict[str, Any]


def witness(s: Snapshot, prior: Snapshot, p: Proposal) -> str:
    """Recheck a reviewed allocation against unchanged inputs before its first start."""
    if (
        prior.clock > s.clock
        or replace(prior, clock=s.clock, base=s.base) != s
        or boundaries(prior) != boundaries(s)
        or any(r.start <= minute(s.clock) for r in p.sessions)
    ):
        return "stale"
    validate(prior, p)
    if p.state == "complete":
        return "complete"
    if any(
        b.outstanding
        and b.reasons == ("not placed",)
        or b.outstanding
        and "below minimum" in b.reasons
        for b in p.balances
    ):
        return "gap"
    return "partial"


def urgency(s: Snapshot, margin: int | None, fit: bool) -> str:
    if margin is None:
        return "review"
    if margin < 0:
        return "critical"
    if margin < s.minimum:
        return "high"
    if margin < s.preferred:
        return "moderate"
    return "low" if fit else "review"


def assess(
    s: Snapshot,
    plan: tuple[Snapshot, Proposal] | None = None,
    *,
    exhausted: frozenset[str] = frozenset(),
    stale: bool = False,
    issue: str | None = None,
) -> Row:
    now = minute(s.clock)
    today = s.clock.astimezone(zone(s.zone)).date()
    tasks = {t.key: t for t in sorted(s.tasks, key=lambda t: t.key)}
    proof = None
    end = None
    status = "stale" if stale else "none"
    try:
        end = boundaries(s)[-1]
        if issue:
            raise Review(issue)
        proof = ledger(s)
    except Review as err:
        issue = (
            str(err)
            if str(err)
            in {
                "missing_availability",
                "outside_coverage",
                "partial_record",
                "reservation_conflict",
                "reservation_prerequisite",
            }
            else "ambiguous_time"
        )
    if plan and not stale and proof:
        try:
            status = witness(s, *plan)
        except Review:
            status = "stale"
    groups: dict[int, list[Task]] = defaultdict(list)
    records = []
    evidence = set()
    reasons = set()
    if issue:
        reasons.add(issue)
        evidence.add("missing_information")
    unknown = 0
    overdue = False
    outside = False
    for t in tasks.values():
        flags = []
        if t.review:
            flags.append("confirm_completion")
        if t.minutes is None:
            unknown += 1
            flags.append(
                "exhausted_estimate" if t.key in exhausted else "missing_estimate"
            )
        if any(k not in tasks or tasks[k].minutes is None for k in t.requires):
            flags.append("unknown_prerequisite")
        if t.due is None:
            flags.append("confirm_time" if t.pending_date else "missing_deadline")
        if flags:
            evidence.add("missing_information")
        if t.due is not None:
            if t.due <= now:
                flags.append("overdue")
                overdue = True
            elif end is not None and t.due > end:
                outside = True
                flags.append("beyond_horizon")
            elif end is not None:
                groups[t.due].append(t)
        reasons.update(flags)
        records.append(
            dict(
                task=t.key,
                assignment=t.assignment,
                minutes=t.minutes,
                due=instant(t.due) if t.due is not None else None,
                remaining_minutes=t.due - now if t.due is not None else None,
                reasons=flags,
            )
        )
    known = credited = 0
    margins = []
    deadlines: list[Row] = []
    for due, group in sorted(groups.items()):
        known += sum(t.minutes or 0 for t in group)
        if proof:
            credited += sum(proof.credits.get(t.key, 0) for t in group)
        capacity = proof.through(due) if proof else None
        margin = None if capacity is None else capacity - (known - credited)
        if margin is not None and known > credited:
            margins.append(margin)
            if margin < 0:
                evidence.add("deadline_shortage")
        deadlines.append(
            dict(
                due=instant(due),
                remaining_minutes=due - now,
                tasks=[t.key for t in group],
                known=known,
                credit=credited if proof else None,
                residual=known - credited if proof else None,
                capacity=capacity,
                margin=margin,
                shortage=max(0, -margin) if margin is not None else None,
            )
        )
    total = proof.through(end) if proof and end is not None else None
    overall = max(0, known - credited - total) if total is not None else None
    if overall:
        evidence.add("overall_shortage")
    if status == "gap":
        evidence.add("heuristic_gap")
    if status == "stale":
        reasons.add("stale_plan")
    fit = bool(tasks) and status == "complete" and not (evidence or outside or overdue)
    if fit:
        evidence.add("verified_fit")
    elif tasks and ("deadline_shortage" not in evidence or outside or unknown):
        evidence.add("undetermined")
    weakest = min(margins) if margins else None
    level = urgency(s, weakest, fit)
    if overdue:
        level = "critical"
    if not tasks:
        level = "empty"
    for row in deadlines:
        row["urgency"] = urgency(s, row["margin"] if row["residual"] else None, fit)
    return dict(
        assessed_at=s.clock,
        next_assessment=instant(now + 1),
        timezone=s.zone,
        start_date=today,
        end_date=today + timedelta(days=s.days - 1),
        days=s.days,
        revision=s.revision,
        active_version=s.base,
        plan_status=status,
        scope="active coursework across terms, confirmed deadlines within range",
        assumptions=[
            "declared windows only",
            "immediate start",
            "fixed locks and ongoing sessions",
            "free minutes may overestimate usable study time",
        ],
        coverage=issue or proof and proof.coverage,
        known_minutes=sum(t.minutes or 0 for t in tasks.values()),
        unknown=unknown,
        in_range_known=known,
        capacity=total,
        overall_shortage=overall,
        minimum_shortage=max(0, -min(margins, default=0)) if proof else None,
        urgency=level,
        needs_review=bool(tasks) and (bool(reasons) or not fit),
        evidence=sorted(evidence),
        reasons=sorted(reasons),
        records=records,
        deadlines=deadlines,
    )
