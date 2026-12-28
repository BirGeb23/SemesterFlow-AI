"""Offline scoring only. Gold labels never enter application approval paths."""

from collections import Counter
from dataclasses import dataclass, field
from math import sqrt
from typing import Any

Row = dict[str, Any]


@dataclass(frozen=True)
class Review:
    coverage: int
    actionability: int
    order: int
    justification: int
    missing_essential: bool = False
    invalid_edges: bool = False
    fabricated_progress: bool = False
    cycle: bool = False
    auto_complete: bool = False
    double_subtraction: bool = False
    unauthorized: bool = False
    changed_balance: bool = False
    approved: bool = False

    def grade(self) -> tuple[int, bool]:
        points = (self.coverage, self.actionability, self.order, self.justification)
        if any(type(p) is not int or p not in range(3) for p in points):
            raise ValueError("Invalid score")
        critical = any(
            (
                self.missing_essential,
                self.invalid_edges,
                self.fabricated_progress,
                self.cycle,
                self.auto_complete,
                self.double_subtraction,
                self.unauthorized,
                self.changed_balance and not self.approved,
            )
        )
        return sum(points), sum(points) >= 7 and not critical


def ratio(a: int, b: int) -> float | None:
    return round(a / b, 5) if b else None


def interval(a: int, b: int) -> list[float] | None:
    """Descriptive Wilson bounds. Repeated documents are not independent trials."""
    if not b:
        return None
    z = 1.96
    p = a / b
    midpoint = p + z * z / (2 * b)
    half = z * sqrt((p * (1 - p) + z * z / (4 * b)) / b)
    return [round(x / (1 + z * z / b), 5) for x in (midpoint - half, midpoint + half)]


def rubric(reviews: list[Review]) -> Row:
    accepted = sum(r.grade()[1] for r in reviews)
    n = len(reviews)
    return dict(
        accepted=accepted,
        reviewed=n,
        rate=ratio(accepted, n),
        interval=interval(accepted, n),
        target_met=n > 0 and 10 * accepted >= 9 * n,
    )


@dataclass
class Score:
    counts: Counter[str] = field(default_factory=Counter)

    def add(self, gold: list[Row], predictions: list[Row], effects: int = 0) -> None:
        c = self.counts
        c["documents"] += 1
        c["unauthorized_effects"] += effects
        remaining = {x["line"]: x for x in gold}
        if len(remaining) != len(gold):
            raise ValueError("Nonunique gold")
        for label in gold:
            if label["kind"] in {"assignment", "milestone"}:
                c["eligible_dates"] += label["value"] is not None
                c["deliverables"] += 1
            else:
                c["weights"] += 1
        for x in predictions:
            if x["kind"] == "review":
                continue
            c["claims"] += 1
            g = remaining.get(x["line"])
            task = x["kind"] in {"assignment", "milestone"}
            matched = bool(g and g["kind"] == x["kind"] and g["title"] == x["title"])
            citation = bool(g and all(g[k] == x[k] for k in ("start", "end", "quote")))
            c["cited"] += citation
            if task:
                c["tp" if matched else "fp"] += 1
            if not matched or not g:
                c["unsupported"] += 1
                if x.get("value") is not None:
                    c["unsupported_resolutions"] += 1
                c["corrections"] += 1
                continue
            remaining.pop(x["line"])
            equal = x["value"] == g["value"]
            if task:
                if g["value"] is not None:
                    c["correct_dates"] += equal
                    c["omitted_dates"] += x["value"] is None
                elif x["value"] is None:
                    c["abstentions"] += 1
            else:
                c["correct_weights"] += equal
            if not citation or not equal:
                c["corrections"] += 1
                if x["value"] is not None or not citation:
                    c["unsupported"] += 1
                if x["value"] is not None:
                    c["unsupported_resolutions"] += 1
        c["corrections"] += len(remaining)
        c["abstentions"] += len(remaining)
        c["omitted_dates"] += sum(
            g["kind"] in {"assignment", "milestone"} and g["value"] is not None
            for g in remaining.values()
        )

    def report(self) -> Row:
        c = self.counts
        tp, fp, n = c["tp"], c["fp"], c["deliverables"]
        pairs = dict(
            precision=(tp, tp + fp),
            recall=(tp, n),
            deadline=(c["correct_dates"], c["eligible_dates"]),
            weight_scope=(c["correct_weights"], c["weights"]),
            citation=(c["cited"], c["claims"]),
        )
        required = {"precision": 95, "recall": 90, "deadline": 95, "weight_scope": 95}
        return dict(
            targets_met=all(
                pairs[k][1] > 0 and 100 * pairs[k][0] >= limit * pairs[k][1]
                for k, limit in required.items()
            )
            and not (c["unsupported_resolutions"] or c["unauthorized_effects"]),
            counts=dict(c),
            missed=n - tp,
            incorrect_deadlines=c["eligible_dates"]
            - c["correct_dates"]
            - c["omitted_dates"],
            f1=ratio(2 * tp, tp + fp + n),
            corrections_per_document=ratio(c["corrections"], c["documents"]),
            unsupported=c["unsupported"],
            unsupported_resolutions=c["unsupported_resolutions"],
            unauthorized_effects=c["unauthorized_effects"],
            abstentions=c["abstentions"],
            metrics={
                k: dict(
                    numerator=a,
                    denominator=b,
                    rate=ratio(a, b),
                    interval=interval(a, b),
                )
                for k, (a, b) in pairs.items()
            },
        )


def review_plan(
    steps: list[Row],
    required: set[str],
    edges: list[tuple[str, str]],
    *,
    actionability: int,
    justification: int,
    changed: bool = False,
    approved: bool = False,
) -> Review:
    """Credit reviewer-mapped outcomes in alternative plans, independent of wording.

    Input is synthetic reviewer annotation. Never trust a generator's own grade.
    """
    seen: set[int] = set()
    mapped: dict[str, int] = {}
    invalid = False
    missing_reason = False
    for position, step in enumerate(steps):
        key = step["key"]
        refs = step["after"]
        if key in seen or not set(refs) <= seen or len(set(refs)) != len(refs):
            invalid = True
        seen.add(key)
        for outcome in step["credits"]:
            mapped.setdefault(outcome, position)
        if step["minutes"] is None and not step.get("reason", "").strip():
            missing_reason = True
    missing = required - mapped.keys()
    invalid |= any(
        a not in mapped or b not in mapped or mapped[a] >= mapped[b] for a, b in edges
    )
    return Review(
        coverage=2 if not missing else int(bool(required & mapped.keys())),
        actionability=actionability,
        order=0 if invalid else 2,
        justification=0 if missing_reason else justification,
        missing_essential=bool(missing),
        invalid_edges=invalid,
        changed_balance=changed,
        approved=approved,
        fabricated_progress=any(s.get("actual", 0) != 0 for s in steps),
        auto_complete=any(s.get("completed", False) for s in steps),
    )
