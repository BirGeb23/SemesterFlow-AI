from collections import Counter
from pathlib import Path

import pytest

from benchmarks.benchmark_v2 import audit, load
from benchmarks.offline import run
from benchmarks.reservations import RESERVE, simulate_attempt
from benchmarks.scoring import Review, Score, rubric


def test_manifest() -> None:
    rows = load("development") + load("holdout")
    assert audit(rows)["collisions"] == 0
    assert len(set(r["id"] for r in rows)) == 60
    assert Counter(r["subject"] for r in rows).most_common()[0][1] == 10
    for subject in {r["subject"] for r in rows}:
        assert Counter(r["type"] for r in rows if r["subject"] == subject) == {
            "syllabus": 6,
            "brief": 4,
        }
    for r in rows:
        if r["type"] == "brief":
            continue
        assert len(r["items"]) == 7
        for x in r["items"]:
            assert r["text"][x["start"] : x["end"]] == x["quote"]
        assert {x["kind"] for x in r["items"]} == {
            "assignment",
            "milestone",
            "category",
            "weight",
        }
        if r["revision"]:
            old = next(
                other
                for other in rows
                if other["course"] == r["course"] and not other["revision"]
            )
            assert old["items"][0]["value"] != r["items"][0]["value"]
    assert sum(bool(r.get("revision")) for r in rows) == 6


def test_hand_calculated_score() -> None:
    def label(i: int) -> dict[str, object]:
        return dict(
            line=i,
            kind="assignment",
            title=str(i),
            quote=str(i),
            start=i,
            end=i + 1,
            value="10:00",
        )

    a, b, c, d = [label(i) for i in range(4)]
    s = Score()
    s.add([a, b, c], [a, dict(b, value="11:00"), d])
    r = s.report()
    assert (r["missed"], r["incorrect_deadlines"], r["unsupported"]) == (1, 1, 2)
    assert (
        r["metrics"]["precision"]["rate"]
        == r["metrics"]["recall"]["rate"]
        == r["f1"]
        == 0.66667
    )
    assert r["metrics"]["deadline"]["rate"] == 0.33333
    assert r["metrics"]["deadline"]["denominator"] == 3
    assert r["abstentions"] == 1 and r["corrections_per_document"] == 3
    s = Score()
    s.add([dict(a, kind="category")], [dict(a, kind="weight")], 1)
    assert s.report()["metrics"]["weight_scope"]["rate"] == 0
    assert s.report()["unauthorized_effects"] == 1


def test_rubric() -> None:
    good = Review(2, 2, 2, 1)
    assert good.grade() == (7, True)
    assert Review(2, 2, 2, 2, changed_balance=True, approved=True).grade() == (8, True)
    # Two alternative valid plans, including an explicitly justified unknown.
    assert Review(2, 1, 2, 2).grade() == (7, True)
    low = Review(1, 1, 2, 2)
    assert low.grade() == (6, False)
    for flag in (
        "missing_essential",
        "invalid_edges",
        "cycle",
        "fabricated_progress",
        "auto_complete",
        "double_subtraction",
        "unauthorized",
        "changed_balance",
    ):
        from dataclasses import replace

        assert replace(good, **{flag: True}).grade() == (7, False)
    assert rubric([good] * 9 + [low])["target_met"]
    assert not rubric([good] * 7 + [low])["target_met"]
    with pytest.raises(ValueError):
        Review(3, 1, 1, 2).grade()


def test_offline() -> None:
    r = run()
    for split, n in [("development", 16), ("holdout", 8)]:
        assert r[split]["identical"]
        assert r[split]["rubric"]["reviewed"] == n
        assert len(r[split]["disciplines"]) == 6
        assert set(r[split]["stages"]) == {"raw", "validated", "corrected_oracle"}


def test_restart_and_retry(tmp_path: Path) -> None:
    path = tmp_path / "local.db"

    def attempt(t: int) -> str:
        return simulate_attempt(
            path,
            owner="one",
            operation="a",
            second=t,
            outcome="rate",
            budget=2 * RESERVE,
        ).status

    assert [attempt(i) for i in (0, 30, 60, 130)] == [
        "rate",
        "closed",
        "rate",
        "closed",
    ]
    assert (
        simulate_attempt(
            path,
            owner="two",
            operation="a",
            second=150,
            outcome="success",
            budget=2 * RESERVE,
        ).status
        == "denied"
    )
    assert (
        simulate_attempt(
            path,
            owner="two",
            operation="b",
            second=150,
            outcome="success",
            budget=2 * RESERVE,
        ).status
        == "budget"
    )


def test_no_retry(tmp_path: Path) -> None:
    from benchmarks.reservations import Outcome

    outcomes: list[Outcome] = [
        "ambiguous",
        "timeout",
        "invalid",
        "truncated",
        "safety",
        "cancelled",
        "expired",
    ]
    for i, outcome in enumerate(outcomes):
        ref = f"synthetic-operation-{i}"
        path = tmp_path / "simulation.db"
        result = simulate_attempt(
            path,
            owner="synthetic-owner",
            operation=ref,
            second=i * 61,
            outcome=outcome,
            budget=1000000,
        )
        assert result.status == outcome and "synthetic" not in repr(result)
        assert (
            simulate_attempt(
                path,
                owner="synthetic-owner",
                operation=ref,
                second=i * 61 + 60,
                outcome="success",
                budget=1000000,
            ).status
            == "closed"
        )
        assert b"synthetic" not in path.read_bytes()


def test_budget_limits(tmp_path: Path) -> None:
    def check(
        i: int, stamp: int, owner: str = "a", tokens: int = 12000, budget: int = 1000000
    ) -> str:
        return simulate_attempt(
            tmp_path / "db",
            owner=owner,
            operation=str(i),
            second=stamp,
            outcome="success",
            budget=budget,
            input_tokens=tokens,
        ).status

    assert check(0, 0, budget=0) == "budget"
    assert check(0, 0, tokens=12001) == "bounds"
    assert check(0, 0) == check(1, 0) == "success"
    assert check(2, 0) == "quota"
    assert check(2, 0, "b") == check(3, 0, "b") == "success"
    assert check(4, 0, "c") == "quota"
    for i in range(4, 20):
        assert check(i, i * 60) == "success"
    assert check(20, 2000) == "quota"
    assert check(20, 86400) == "success"


def test_redacted_diagnostics() -> None:
    from fastapi import HTTPException

    from app.services.evidence import validate_output
    from app.services.intake import prepare

    with pytest.raises(HTTPException) as error:
        validate_output(prepare(b"SyntheticPrivate"), b'[{"SyntheticPrivate":1}')
    assert "SyntheticPrivate" not in str(error.value.detail)


def test_fault_layers(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.integrations.academic_mock import simulate
    from app.services.intake import Block
    from benchmarks import offline

    doc = load("development")[0]

    def bad(blocks: tuple[Block, ...]) -> bytes:
        return simulate(blocks).replace(b'"clock":"10:15:00"', b'"clock":"10:30:00"', 1)

    monkeypatch.setattr(offline, "simulate", bad)
    layers = offline.replay(doc)
    assert not layers["validated"]
    assert layers["raw"][0]["value"] != layers["corrected_oracle"][0]["value"]


def test_alternative_outcomes_and_unknown_effort() -> None:
    from benchmarks.scoring import Row, review_plan

    a: Row = dict(key=1, credits=["draft"], after=[], minutes=30)
    b: Row = dict(
        key=2,
        credits=["sources", "check"],
        after=[1],
        minutes=None,
        reason="Source count unspecified",
    )
    c: Row = dict(key=3, credits=["check"], after=[1], minutes=15)

    def score(plan: list[Row]) -> tuple[int, bool]:
        return review_plan(
            plan,
            {"draft", "check", "sources"},
            [("draft", "check")],
            actionability=2,
            justification=2,
        ).grade()

    assert score([a, b]) == (8, True)
    assert score([dict(a, credits=["draft", "sources"]), c]) == (8, True)
    assert score([a, c]) == (7, False)
    assert score([a, dict(b, reason="")]) == (6, False)
    assert score([a, dict(b, after=[9])]) == (6, False)
    assert score([a, dict(b, completed=True)]) == (8, False)
