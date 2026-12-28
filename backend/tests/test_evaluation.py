from collections import Counter

from benchmarks.benchmark_v2 import audit, load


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
