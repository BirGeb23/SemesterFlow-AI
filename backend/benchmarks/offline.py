"""Synthetic replay. This module has no model transport, credentials or persistence."""

import json
from statistics import pvariance
from typing import Any

from fastapi import HTTPException

from app.integrations.academic_mock import simulate, suggestions
from app.services.evidence import Fact, schema, validate_output
from app.services.intake import Block, prepare
from benchmarks.benchmark_v2 import audit, load
from benchmarks.scoring import Review, Score, rubric

Row = dict[str, Any]


def prediction(b: Block, f: Fact) -> Row:
    value = f.percent
    if f.deadline:
        d = f.deadline
        value = f"{d.day} {str(d.clock)[:5]} {d.zone}"
    return dict(
        line=f.line,
        kind=f.kind,
        title=f.title,
        value=value,
        quote=f.quote,
        start=b.start,
        end=b.start + len(f.quote),
    )


def replay(doc: Row) -> dict[str, list[Row]]:
    blocks = prepare(doc["text"].encode())
    facts = schema.validate_json(simulate(blocks), strict=True)
    outputs: dict[str, list[Row]] = {"raw": [], "validated": []}
    try:
        checked = validate_output(blocks, schema.dump_json(facts))
    except HTTPException:
        checked = []
    for b, f in zip(blocks, facts, strict=True):
        if f.kind in ("requirement", "review"):
            continue
        row = prediction(b, f)
        outputs["raw"].append(row)
        if checked:
            outputs["validated"].append(row)
    # Explicit simulated human restoration, never evidence of student performance.
    outputs["corrected_oracle"] = doc["items"]
    return outputs


def scripted_grade(doc: Row) -> Review:
    steps = suggestions("decomposition")
    titles = " ".join(str(s["title"]) for s in steps).lower()
    hits = sum(x.lower() in titles for x in doc["outcomes"])
    # Conservative fixture diagnostic only. A human may credit alternative steps.
    return Review(
        coverage=2 if hits == len(doc["outcomes"]) else int(hits > 0),
        actionability=2,
        order=1 if doc["dependencies"] else 2,
        justification=0,
        missing_essential=hits < len(doc["outcomes"]),
    )


def evaluate(rows: list[Row]) -> Row:
    scores = {k: Score() for k in ("raw", "validated", "corrected_oracle")}
    grades = []
    for r in rows:
        if r["type"] == "brief":
            grades.append(scripted_grade(r))
        else:
            for stage, items in replay(r).items():
                scores[stage].add(r["items"], items)
    attempts = sum(3 if r["type"] == "brief" else 1 for r in rows)
    return dict(
        stages={k: s.report() for k, s in scores.items()},
        rubric=rubric(grades),
        simulated_calls=attempts,
        simulated_ms_per_call=125,
        reservation_usd=round(attempts * 0.0136, 4),
    )


def run() -> Row:
    dev, held = load("development"), load("holdout")
    report: Row = {
        "mode": "synthetic provisional; no provider or student",
        "audit": audit(dev + held),
    }
    for split, rows in [("development", dev), ("holdout", held)]:
        repeats = [evaluate(rows) for _ in range(3)]
        report[split] = dict(
            **repeats[0],
            repeat_count=3,
            validated_f1_variance=pvariance(
                [x["stages"]["validated"]["f1"] for x in repeats]
            ),
            identical=all(r == repeats[0] for r in repeats),
            disciplines={
                s: evaluate([r for r in rows if r["subject"] == s])
                for s in sorted({r["subject"] for r in rows})
            },
        )
    return report


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
