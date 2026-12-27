"""Synthetic gold labels generated from facts independently of extraction."""

from typing import Any

SUBJECTS = {
    "Computer science": (
        "Compiler lab",
        "Code review",
        "Complexity quiz",
        "Design report",
        "Demo",
    ),
    "Mathematics": (
        "Proof set",
        "Algebra test",
        "Geometry project",
        "Calculus lab",
        "Oral exam",
    ),
    "Natural sciences": (
        "Field notes",
        "Lab report",
        "Safety quiz",
        "Methods draft",
        "Poster",
    ),
    "Humanities": (
        "Translation",
        "Commentary",
        "Essay draft",
        "Seminar",
        "Reading log",
    ),
    "Business": ("Case study", "Forecast", "Pitch", "Market analysis", "Budget"),
    "Social sciences": (
        "Survey",
        "Policy memo",
        "Methods paper",
        "Debate",
        "Interview plan",
    ),
}
# Template families 4 and 5 are reserved from development.
FORMATS = (
    "{t} due {d}",
    "{t} — due: {d}",
    "{t} | due {d}",
    "Milestone: {t} due {d}",
    "{t} deadline {d}",
    "{t} (submit by {d})",
)


def corpus() -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    for subject, names in SUBJECTS.items():
        for family in (0, 1, 2, 3 if len(docs) < 10 else 4, 5):
            rows: list[dict[str, Any]] = []
            for i, title in enumerate(names):
                when = f"2027-03-{i + 11:02} 16:00 UTC" if i < 4 else "March 18"
                line = FORMATS[family].format(t=title, d=when)
                rows.append(
                    dict(
                        title=title,
                        line=i + 1,
                        span=[0, len(line)],
                        quote=line,
                        deadline=when if i < 4 else None,
                        ambiguous=i == 4,
                    )
                )
            docs.append(
                dict(
                    subject=subject,
                    template=family,
                    held=family >= 4,
                    text="\n".join(r["quote"] for r in rows)
                    + "\nCategory: Projects 40%",
                    items=rows,
                    weight=dict(scope="category", percent=40, line=6),
                )
            )
    return docs


def briefs() -> list[str]:
    return [
        f"{name} brief: prepare an outline, draft and check the rubric."
        for names in SUBJECTS.values()
        for name in names
    ][:20]


def metrics(
    tp: int,
    fp: int,
    fn: int,
    correct_dates: int,
    dated: int,
    weights: int,
    weight_count: int,
    supported: int,
    claims: int,
    corrections: int,
    documents: int,
    latency_ms: float,
    cost_usd: float,
) -> dict[str, float | None]:
    def ratio(x: int, y: int) -> float | None:
        return x / y if y else None

    return dict(
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
        deadline=ratio(correct_dates, dated),
        weight_scope=ratio(weights, weight_count),
        citation_support=ratio(supported, claims),
        unsupported=claims - supported,
        missed=fn,
        incorrect_dates=dated - correct_dates,
        corrections_per_document=ratio(corrections, documents),
        latency_ms=latency_ms,
        cost_usd=cost_usd,
    )
