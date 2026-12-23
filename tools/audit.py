"""Audit checked-in lockfiles only. Never install or run the emulator CLI in CI."""

import json
import subprocess
from pathlib import Path

# Reassess at each phase and whenever a version, path or workflow changes.
known = {
    "archiver": "7.0.1",
    "archiver-utils": "5.0.2",
    "zip-stream": "6.0.1",
    "exegesis": "4.3.0",
    "firebase-tools": "16.0.1",
    "glob": "10.5.0",
    "minimatch": "9.0.9",
}
advisories = {
    "glob": {"GHSA-3g3m-2fjr-6pw4"},
    "minimatch": {"GHSA-g3hv-75wg-m249", "GHSA-c859-jr93-m5j4"},
}


def audit(directory: str) -> bool:
    root = Path(__file__).resolve().parents[1] / directory
    lock = json.loads((root / "package-lock.json").read_text())["packages"]
    result = subprocess.run(
        ["npm", "audit", "--package-lock-only", "--ignore-scripts", "--json"],
        cwd=root,
        capture_output=True,
        check=False,
    )
    report = json.loads(result.stdout)
    if result.returncode not in (0, 1) or "vulnerabilities" not in report:
        raise RuntimeError("Cannot verify npm advisory data")
    findings = report["vulnerabilities"]
    print(directory, report["metadata"]["vulnerabilities"])
    clean = True
    for name, finding in findings.items():
        allowed = advisories.get(name, set())
        ids = {
            x["url"].rsplit("/", 1)[-1] for x in finding["via"] if isinstance(x, dict)
        }
        print(directory, name, finding["severity"], sorted(ids))
        paths = {f"node_modules/{name}"}
        if name in advisories:
            paths = {
                f"node_modules/{parent}/node_modules/{name}"
                for parent in ("archiver-utils", "exegesis")
            }
        if (
            directory != "tools/firebase"
            or name not in known
            or not ids <= allowed
            or finding["severity"] not in ("low", "moderate")
            or not set(finding["nodes"]) <= paths
            or any(lock[n]["version"] != known[name] for n in finding["nodes"])
        ):
            clean = False
    return clean


if __name__ == "__main__":
    if not all([audit("frontend"), audit("tools/firebase")]):
        raise SystemExit("Unexpected dependency exposure. Review before proceeding.")
