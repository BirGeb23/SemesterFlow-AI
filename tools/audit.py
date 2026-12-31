"""Audit lockfiles without installing or running the Auth CLI. See docs/phase-8b-security.md."""

import hashlib
import json
import subprocess
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTH = "tools/firebase"
SCOPE = "tools/firebase:demo-semesterflow:auth:127.0.0.1:9099:synthetic-offline-only"
APPROVAL = datetime(2026, 12, 31, 4, 24, 10, tzinfo=UTC)
PREFIX = "https://github.com/advisories/"
LEVELS = ("info", "low", "moderate", "high", "critical")
NESTED = ("archiver-utils", "exegesis")
GLOB = {f"node_modules/{p}/node_modules/glob": "10.5.0" for p in NESTED}
MINI = {f"node_modules/{p}/node_modules/minimatch": "9.0.9" for p in NESTED}
ALL_GLOB = {**GLOB, "node_modules/glob": "14.0.9"}
# npm combines different versions' advisories in a single package entry.
# Keep individual ranges and applicable nodes separate from the package union.
ORIGINAL = {
    "GHSA-3g3m-2fjr-6pw4": ("glob", "moderate", ">=9.0.0 <13.0.7", GLOB),
    "GHSA-g3hv-75wg-m249": ("minimatch", "moderate", ">=7.0.0 <11.0.1", MINI),
    "GHSA-c859-jr93-m5j4": ("minimatch", "moderate", ">=7.4.0 <=11.0.7", MINI),
}
TEMPORARY = {
    "GHSA-ph72-6qx5-m2gq": ("glob", "moderate", ">=10.4.0 <=15.0.4", ALL_GLOB),
    "GHSA-w4g8-mp59-hhc3": ("glob", "low", ">=9.2.0 <15.0.14", ALL_GLOB),
}
PARENTS = {
    "firebase-tools": "16.0.1",
    "archiver": "7.0.1",
    "zip-stream": "6.0.1",
    "archiver-utils": "5.0.2",
    "exegesis": "4.3.0",
    "exegesis-express": "4.0.0",
}
# Freeze the reviewed tree including every incoming edge and deduplicated alias.
PINS = {
    "package-lock.json": "7ad4fa2d0f6dac792d64f1236e57289e5e3d73a9299a9c651dd1982dbd991d5d",
    "package.json": "941e8cb42e5b8e56568832312f9d22531fbbb901ec234c6fbd308085c0c15101",
    "firebase.json": "44b599e1e1f576b96879597ce285208e3c07ddb09a9fc191834b00610a7eea9f",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def decode(raw):
    return json.loads(
        raw,
        object_pairs_hook=unique,
        parse_constant=lambda _: require(False, "invalid number"),
    )


def check_window(meta, now):
    require(
        meta
        == {
            "scope": SCOPE,
            "approved": "2026-12-31T04:24:10Z",
            "expires": "2027-01-30T04:24:10Z",
            "advisories": list(TEMPORARY),
        },
        "missing or changed decision",
    )
    end = datetime.fromisoformat(meta["expires"])
    require(
        end == APPROVAL + timedelta(days=30) and APPROVAL <= now < end,
        "temporary approval expired or not active",
    )


def check_files(directory, root):
    folder = root / directory
    if directory == AUTH:
        for name, digest in PINS.items():
            require(
                hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest,
                f"review required for {name}",
            )
    lock = decode((folder / "package-lock.json").read_bytes())
    packages = lock["packages"]
    require(
        lock["lockfileVersion"] == 3 and "" in packages and len(packages) > 1,
        "invalid lock",
    )
    for path, item in packages.items():
        if not path:
            continue
        name = item.get("name", path.split("/")[-1])
        if directory == AUTH:
            require(item.get("dev") is True, "tooling outside development scope")
        elif item.get("dev") is not True:
            require(
                name not in {"firebase-tools", "glob", "minimatch"}
                and path.split("/")[-1] not in {"firebase-tools", "glob", "minimatch"},
                "production dependency exposure",
            )
    if directory == AUTH:
        for path, v in {
            **ALL_GLOB,
            **MINI,
            **{"node_modules/" + n: v for n, v in PARENTS.items()},
        }.items():
            require(packages[path]["version"] == v, "unexpected tool version")
    return packages


def validate(directory, report, code, packages):
    require(
        directory in ("frontend", AUTH)
        and "error" not in report
        and type(report["auditReportVersion"]) is int
        and report["auditReportVersion"] == 2,
        "invalid audit",
    )
    rows = report["vulnerabilities"]
    require(
        isinstance(rows, dict) and code == int(bool(rows)),
        "audit execution or result mismatch",
    )
    counts = report["metadata"]["vulnerabilities"]
    deps = report["metadata"]["dependencies"]
    require(
        all(
            type(deps[k]) is int and deps[k] >= 0
            for k in ("prod", "dev", "optional", "peer", "peerOptional", "total")
        )
        and deps["total"] >= max(deps["prod"], deps["dev"])
        and deps["dev"] > 0
        and deps["prod"] > 0,
        "missing dependency counts",
    )
    require(
        set(counts) == set(LEVELS) | {"total"}
        and all(type(n) is int and n >= 0 for n in counts.values()),
        "invalid totals",
    )
    totals = Counter(r["severity"] for r in rows.values())
    require(
        counts["total"] == len(rows)
        and all(counts[level] == totals[level] for level in LEVELS),
        "inconsistent audit totals",
    )
    if directory == "frontend":
        require(not rows, "frontend findings outside policy")
        return []
    require(deps["prod"] == 1 and deps["dev"] > 0, "unexpected production scope")
    require(
        set(rows)
        in (
            {"firebase-tools", "glob", "minimatch"},
            {
                "firebase-tools",
                "glob",
                "minimatch",
                "archiver",
                "archiver-utils",
                "zip-stream",
                "exegesis",
            },
        ),
        "unexpected aggregate graph",
    )
    # Only nested minimatch is affected. The CLI's own minimatch is 3.1.5.
    affected_edges = {
        "firebase-tools": {"glob", "archiver", "exegesis"},
        "archiver": {"zip-stream", "archiver-utils"},
        "zip-stream": {"archiver-utils"},
        "archiver-utils": {"glob"},
        "exegesis": {"glob"},
        "glob": {"minimatch"},
        "minimatch": set(),
    }
    specs = {**ORIGINAL, **TEMPORARY}
    seen = set()
    for name, row in rows.items():
        require(
            row["name"] == name,
            "unapproved package",
        )
        require(
            row["severity"] == "moderate"
            and row["isDirect"] is (name == "firebase-tools"),
            "aggregate severity or directness changed",
        )
        require(
            isinstance(row["range"], str)
            and row["range"]
            and isinstance(row["effects"], list),
            "incomplete finding",
        )
        nodes = row["nodes"]
        expected = {"glob": ALL_GLOB, "minimatch": MINI}.get(
            name, {"node_modules/" + name: PARENTS.get(name)}
        )
        require(
            isinstance(nodes, list) and sorted(nodes) == sorted(expected),
            "unexpected paths",
        )
        for node, v in expected.items():
            require(
                packages[node]["version"] == v and packages[node]["dev"] is True,
                "version or exposure change",
            )
        via = row["via"]
        require(isinstance(via, list) and via, "missing advisory evidence")
        links = sorted(x for x in via if isinstance(x, str))
        require(
            links == sorted(affected_edges[name] & set(rows)),
            "missing or duplicate dependency edge",
        )
        for item in via:
            if isinstance(item, str):
                require(
                    item in rows
                    and item in packages[nodes[0]]["dependencies"]
                    and name in rows[item]["effects"],
                    "unexpected dependency relationship",
                )
                continue
            url = item["url"]
            key = url.split("/")[-1]
            require(
                key in specs and url == PREFIX + key and key not in seen,
                "unknown or duplicate advisory " + key,
            )
            pkg, level, affected, paths = specs[key]
            require(
                pkg == name == item["name"] == item["dependency"]
                and level == item["severity"]
                and affected == item["range"]
                and set(paths) <= set(nodes),
                "changed advisory " + key,
            )
            seen.add(key)
    for name, row in rows.items():
        require(
            sorted(row["effects"])
            == sorted(n for n, r in rows.items() if name in r["via"]),
            "incomplete dependency relationships",
        )
    require(
        seen == set(specs) and "firebase-tools" in rows,
        "missing evidence, do not infer resolution",
    )
    return [
        f"CONDITIONALLY ACCEPTED ({'temporary' if k in TEMPORARY else 'original'}) {k} {level} "
        + ", ".join(f"{p}@{v}" for p, v in paths.items())
        for k, (_, level, _, paths) in specs.items()
    ]


def audit(directory, root=ROOT):
    packages = check_files(directory, root)
    run = subprocess.run(
        [
            "npm",
            "audit",
            "--package-lock-only",
            "--include=dev",
            "--ignore-scripts",
            "--json",
        ],
        check=False,
        cwd=root / directory,
        capture_output=True,
        timeout=120,
    )
    require(run.returncode in (0, 1), "audit execution failed")
    report = decode(run.stdout)
    # Show individual evidence even if the exception is expired or a new ID blocks it.
    for package, row in report["vulnerabilities"].items():
        for via in row["via"]:
            if isinstance(via, dict):
                print("OBSERVED", json.dumps([package, via["url"], via["severity"]]))
    if directory == AUTH:
        meta = decode((root / "tools/temporary-auth-review.json").read_bytes())
        check_window(meta, datetime.now(UTC))
        print("Temporary scope", meta["scope"], "expires", meta["expires"])
    lines = validate(directory, report, run.returncode, packages)
    print(directory, report["metadata"]["vulnerabilities"])
    for line in lines:
        print(line)
    print(
        directory,
        "accepted",
        len(lines),
        "resolved 0 (no remediation verified), unapproved 0",
    )


def main():
    failed = False
    for directory in ("frontend", AUTH):
        try:
            audit(directory)
        except (
            OSError,
            subprocess.SubprocessError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            IndexError,
        ) as error:
            print(
                directory,
                "UNAPPROVED or incomplete evidence, resolved 0",
                ascii(str(error)),
            )
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
