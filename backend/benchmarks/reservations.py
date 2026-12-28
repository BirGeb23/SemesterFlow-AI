"""Simulation-only ledger. Units are millionths of a hypothetical USD."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Literal

Outcome = Literal[
    "success",
    "safety",
    "invalid",
    "truncated",
    "timeout",
    "ambiguous",
    "rate",
    "cancelled",
    "expired",
]
RESERVE = 13600


@dataclass(frozen=True)
class Result:
    status: str
    attempts: int


def simulate_attempt(
    path: Path,
    *,
    owner: str,
    operation: str,
    second: int,
    outcome: Outcome,
    budget: int = 0,
    input_tokens: int = 12000,
    output_tokens: int = 4000,
    retry_after: int = 60,
) -> Result:
    """One simulated instantaneous attempt. No transport, request body or secrets."""
    if outcome not in {
        "success",
        "safety",
        "invalid",
        "truncated",
        "timeout",
        "ambiguous",
        "rate",
        "cancelled",
        "expired",
    }:
        raise ValueError("Invalid simulated outcome")
    if not 0 < input_tokens <= 12000 or not 0 < output_tokens <= 4000 or second < 0:
        return Result("bounds", 0)
    user = sha256(owner.encode()).hexdigest()
    ref = sha256(operation.encode()).hexdigest()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS attempts (owner TEXT, ref TEXT, "
            "stamp INT, outcome TEXT, earliest INT)"
        )
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute(
            "SELECT owner,outcome,earliest FROM attempts WHERE ref=? ORDER BY stamp",
            (ref,),
        ).fetchall()
        n = len(prior)
        if prior and prior[0][0] != user:
            return Result("denied", 0)
        if n and (n > 1 or prior[-1][1] != "rate" or second < prior[-1][2]):
            return Result("closed", n)
        if outcome in {"expired", "cancelled"}:
            db.execute(
                "INSERT INTO attempts VALUES(?,?,?,?,?)",
                (user, ref, second, outcome, second),
            )
            return Result(outcome, n)
        stamps = db.execute(
            "SELECT owner,stamp FROM attempts WHERE outcome "
            "NOT IN ('cancelled','expired')"
        ).fetchall()
        if (len(stamps) + 1) * RESERVE > budget:
            return Result("budget", n)
        if any(t > second for _, t in stamps):
            return Result("clock", n)
        recent = [u for u, t in stamps if t > second - 60]
        if (
            len(recent) >= 4
            or recent.count(user) >= 2
            or sum(t // 86400 == second // 86400 for _, t in stamps) >= 20
        ):
            return Result("quota", n)
        db.execute(
            "INSERT INTO attempts VALUES(?,?,?,?,?)",
            (user, ref, second, outcome, second + max(1, retry_after)),
        )
        return Result(outcome, n + 1)
