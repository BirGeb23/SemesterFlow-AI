"""Synthetic PostgreSQL timing harness. Run with PYTHONPATH=tests:. from backend."""

import json
import math
import statistics
import sys
import tracemalloc
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from datetime import time, timedelta
from threading import Barrier, Event
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_academic import (
    api,
    change,
    decide,
    fixed,
    generate_plan,
    plan_clock,
    schedule_setup,
    seed_group,
    sleep,
    task,
)

from app.api.v1 import proposals, schedule
from app.api.v1.identity import current
from app.db.academic import assignments, commitments, courses, rules, terms
from app.db.models import Preferences, User
from app.db.schedule import versions
from app.repositories import schedule as plans
from app.repositories.academic import Records
from app.scheduling.calendar import minute
from app.scheduling.model import Session as Block
from app.services import proposal_limits


@contextmanager
def dataset(n, days, stress=False):
    with pytest.MonkeyPatch.context() as mp:
        fixture = api.__wrapped__(mp)
        client = next(fixture)
        try:
            now = fixed.replace(hour=19 if stress else 8)
            client.app.dependency_overrides[plan_clock] = lambda: now
            term = client.send_data(
                "terms",
                dict(title="Benchmark", starts_on="2027-01-01", ends_on="2027-05-01"),
            )
            with Session(client.app.state.engine, expire_on_commit=False) as db:
                owner = db.scalar(
                    select(terms.c.user_id).where(terms.c.id == term["id"])
                )
                repo = Records(db, db.get_one(User, owner, with_for_update=True))

                def values(**kw):
                    return dict(
                        user_id=owner, creation_key=uuid4(), fingerprint="0" * 64, **kw
                    )

                course = db.scalar(
                    courses.insert()
                    .values(**values(title="Study", term_id=term["id"]))
                    .returning(courses.c.id)
                )
                db.execute(
                    assignments.insert(),
                    [
                        values(
                            course_id=course,
                            title=f"Task {i}",
                            initial_estimate_minutes=60,
                            due_at=fixed + timedelta(days=days - 1, hours=14),
                            due_zone="UTC",
                        )
                        for i in range(n)
                    ],
                )
                db.execute(
                    rules.insert(),
                    [
                        values(
                            kind="available",
                            weekday=i % 7,
                            local_start=time(0 if stress else 9, i // 7),
                            local_end=time(22),
                            ends_next_day=False,
                            zone="UTC",
                            effective_from=now.date(),
                        )
                        for i in range(128 if stress else 7)
                    ],
                )
                if stress:
                    db.execute(
                        commitments.insert(),
                        [
                            values(
                                kind="essential",
                                zone="UTC",
                                starts_at=fixed + timedelta(days=1, minutes=i),
                                ends_at=fixed + timedelta(days=1, minutes=i + 1),
                            )
                            for i in range(512)
                        ],
                    )
                    prefs = db.get_one(Preferences, owner)
                    prefs.minimum_session_minutes = 1
                    prefs.break_minutes = 1
                    prefs.daily_limit_minutes = 600
                    db.flush()
                snap = schedule.capture(repo, days, now)
                if stress:
                    start = minute(now) - 1100
                    snap = replace(
                        snap,
                        reservations=tuple(
                            Block(
                                start + i * 2,
                                start + i * 2 + 1,
                                snap.tasks[0].key,
                                True,
                            )
                            for i in range(512)
                        ),
                    )
                result = schedule.generate(snap)
                draft = plans.store(repo, snap, result, uuid4(), dict(days=days))
                plans.decide(repo, draft, "active", uuid4(), "0" * 64, now)
                db.commit()
                if stress:
                    assert len(schedule.capture(repo, days, now).reservations) == 512
            yield client, dict(revision=snap.revision, base_id=str(draft["id"])), days
        finally:
            fixture.close()


@contextmanager
def example(kind):
    with pytest.MonkeyPatch.context() as mp:
        fixture = api.__wrapped__(mp)
        client = next(fixture)
        try:
            if kind == "siblings":
                base = seed_group(client)
            else:
                path = schedule_setup(client, 180 if kind == "partial" else 60)
                if kind == "outside":
                    rule = dict(
                        sleep,
                        weekday=1,
                        kind="available",
                        local_start="09:00",
                        local_end="11:10",
                        ends_next_day=False,
                    )
                    client.send_data(
                        "availability",
                        dict(revision=client.read("revision"), rules=[rule]),
                        "PUT",
                        200,
                    )
                    change(
                        client,
                        path,
                        deadline=dict(day="2027-01-12", clock="12:00", zone="UTC"),
                    )
                    base = client.send_data("schedules/generate", dict(days=2))
                else:
                    base = generate_plan(client)
                if kind == "partial":
                    base = None
                else:
                    decide(client, base)
                if kind in ("locked", "outside"):
                    client.send_data(
                        "study-sessions/" + base["sessions"][0]["id"],
                        dict(locked=True, revision=1),
                        "PATCH",
                        200,
                    )
                if kind == "unknown":
                    task(client, None)
            yield (
                client,
                dict(
                    revision=client.read("revision"),
                    base_id=base["id"] if base else None,
                ),
                1,
            )
        finally:
            fixture.close()


def prepare(data, group):
    client, base, days = data
    key = str(uuid4())
    name = "generate_recovery_plan" if group else "generate_schedule"
    args = {"days": days}
    if group:
        args["reason"] = "missed"
    body = dict(**base, call=dict(id="request", name=name, args=args))
    scope = client.send_data("agent/proposal-scope", body, key=key, status=200)
    return client, key, scope


def request(op):
    client, key, scope = op
    start = perf_counter()
    r = client.post(
        "agent/proposal-intents", json=scope, headers={"Idempotency-Key": key}
    )
    return (perf_counter() - start) * 1000, r


@contextmanager
def timing(metrics):
    def wrap(fn, key):
        def timed(*args, **kwargs):
            start = perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                metrics[key] += (perf_counter() - start) * 1000

        return timed

    with ExitStack() as stack:
        for module, name, metric in [
            (proposals, "generate", "engine"),
            (proposals, "compare", "engine"),
            (proposals, "validate", "validator"),
            (plans, "store", "store"),
            (proposals, "publish", "commit"),
        ]:
            stack.enter_context(
                patch.object(module, name, wrap(getattr(module, name), metric))
            )
        yield


def trial(data, group, trace, signatures, kind):
    metrics = Counter()
    start = perf_counter()
    op = prepare(data, group)
    metrics["scope"] = (perf_counter() - start) * 1000
    client, key, scope = op
    with timing(metrics):
        if trace:
            tracemalloc.start()
        try:
            ms, res = request(op)
            metrics["request"] = ms
            metrics["bytes"] = len(res.content)
        finally:
            if trace:
                metrics["KiB"] = tracemalloc.get_traced_memory()[1] / 1024
                tracemalloc.stop()
    receipt = res.json().get("receipt")
    if res.status_code != 200 or not receipt:
        return dict(
            metrics,
            error=res.status_code,
            outcome=res.json().get("outcome", "rejected"),
        )
    start = perf_counter()
    status = client.send_data(
        "agent/proposal-status",
        dict(operation=key, name=scope["call"]["name"]),
        status=200,
    )
    metrics["status"] = (perf_counter() - start) * 1000
    assert receipt == status["receipt"]
    with Session(client.app.state.engine) as db:
        match = versions.c.event_id if group else versions.c.id
        content = tuple(
            sorted(
                db.scalars(
                    select(versions.c.content_digest).where(match == receipt["id"])
                )
            )
        )
    signatures.add(content)
    assert len(signatures) == 1
    if kind == "siblings":
        assert len(content) == 2
    if kind == "outside":
        assert not content and receipt["state"] == "blocked"
    if kind == "partial":
        assert receipt["state"] == "partial"
    if kind == "unknown":
        assert res.json()["summary"]["unknown"] == 1
    if kind == "locked":
        assert res.json()["summary"]["options"][0]["reserved"] > 0
    if kind == "complete":
        assert receipt["state"] == "ready"
    path = ("recovery/" if group else "schedules/") + receipt["id"] + "/reject"
    client.send_data(path, dict(digest=receipt["digest"]), status=200)
    return metrics


def cell(n, days, group, stress, kind=None):
    rows = []
    for batch in range(6):
        signatures = set()
        with example(kind) if kind else dataset(n, days, stress) as data:
            for _i in range(6 if batch < 5 else 2):
                row = trial(data, group, len(rows) == 31, signatures, kind)
                if "error" in row:
                    print("failed", len(rows), row, flush=True)
                rows.append(row)
    summary = dict(
        size=n,
        kind=kind,
        days=days,
        group=group,
        stress=stress,
        first=round(rows[0]["request"], 2),
        peak=round(rows[-1]["KiB"], 1),
    )
    for k in (
        "scope",
        "request",
        "engine",
        "validator",
        "store",
        "commit",
        "status",
        "bytes",
    ):
        samples = sorted(r[k] for r in rows[1:31] if k in r)
        if samples:
            summary[k] = [
                round(x, 3)
                for x in (
                    statistics.median(samples),
                    samples[math.ceil(0.95 * len(samples)) - 1],
                    max(samples),
                )
            ]
    bound = ({10: 400, 50: 800, 100: 1500} if group else {10: 250, 50: 500, 100: 1000})[
        n
    ]
    summary["exceptions"] = [
        (i, dict(r))
        for i, r in enumerate(rows)
        if "error" in r or r["request"] > bound or r["status"] > 250 or r["KiB"] > 32768
    ]
    print(json.dumps(summary), flush=True)


def contention(count, group):
    with ExitStack() as stack:
        ops = [
            prepare(stack.enter_context(dataset(100, 14)), group) for _ in range(count)
        ]
        barrier = Barrier(count)

        def work(op):
            barrier.wait(timeout=10)
            return request(op)

        ready = Event()
        original = proposals.compare if group else proposals.generate

        def slow(*args, **kw):
            if count > 2:
                ready.wait(1)
            return original(*args, **kw)

        def principal(request, db):
            return request.app.dependency_overrides[current](request, db)

        with (
            patch.object(proposals, "current", principal),
            patch.object(proposals, "compare" if group else "generate", slow),
            ThreadPoolExecutor(count) as pool,
        ):
            futures = [pool.submit(work, op) for op in ops]
            if count > 2:
                from concurrent.futures import wait

                wait(futures, timeout=0.4)
                ready.set()
            responses = [f.result() for f in futures]
        print(
            "contention",
            group,
            count,
            [(round(t, 1), r.status_code) for t, r in responses],
            flush=True,
        )
        for (_, r), (client, _, _) in zip(responses, ops, strict=True):
            assert r.status_code in (200, 429)
            assert len(client.read("agent/recent-drafts")["drafts"]) == int(
                r.status_code == 200
            )
        assert not proposal_limits.workers


def segmented_trace():
    """Measure complementary request phases when full tracing trips the CPU guard."""
    from app.scheduling import engine

    with dataset(100, 14, True) as data:
        peaks = []
        signatures = set()
        original = engine.allocate
        for segment in ("capture", "routine", "deadlines", "write"):

            def transition(section, target=segment):
                if tracemalloc.is_tracing():
                    peaks.append(tracemalloc.get_traced_memory()[1] / 1024)
                    tracemalloc.stop()
                if section == target:
                    tracemalloc.start()

            def trace(*args, **kwargs):
                second = kwargs["protect"]
                transition("deadlines" if second else "routine")
                result = original(*args, **kwargs)
                if second:
                    transition("write")
                return result

            with patch.object(engine, "allocate", trace):
                transition("capture")
                try:
                    row = trial(data, True, False, signatures, None)
                finally:
                    transition("end")
                print(segment, peaks[-1], dict(row), flush=True)
                assert "error" not in row
        assert len(peaks) == 4
        print("sum of observed peaks KiB", sum(peaks), flush=True)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["normal", "stress", "examples", "concurrent"]:
        if mode == "segments":
            segmented_trace()
        elif mode == "examples":
            for case in (
                "complete",
                "partial",
                "unknown",
                "locked",
                "outside",
                "siblings",
            ):
                cell(10, 1, case in ("outside", "siblings"), False, case)
        elif mode == "concurrent":
            for group in (False, True):
                for n in (2, 4, 8):
                    for _ in range(30 if n == 2 else 1):
                        contention(n, group)
        else:
            for n in (100,) if mode == "stress" else (10, 50, 100):
                for days in (7, 14):
                    for group in (False, True):
                        cell(n, days, group, mode == "stress")
