"""Offline policy tests. No npm execution, writes to the checkout or network."""

import io
import json
import subprocess
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import audit

END = datetime(2027, 1, 30, 4, 24, 10, tzinfo=UTC)


def fixture():
    def finding(name, key, affected, severity="moderate"):
        return {
            "name": name,
            "dependency": name,
            "url": "https://github.com/advisories/GHSA-" + key,
            "range": affected,
            "severity": severity,
        }

    def package(name, paths, via, effects):
        return {
            "name": name,
            "nodes": paths,
            "severity": "moderate",
            "range": "synthetic",
            "via": via,
            "effects": effects,
            "isDirect": name == "firebase-tools",
        }

    parents = [
        "node_modules/" + p + "/node_modules/" for p in ["archiver-utils", "exegesis"]
    ]
    return {
        "auditReportVersion": 2,
        "metadata": {
            "vulnerabilities": {
                "info": 0,
                "low": 0,
                "moderate": 3,
                "high": 0,
                "critical": 0,
                "total": 3,
            },
            "dependencies": {
                "prod": 1,
                "dev": 577,
                "peer": 0,
                "optional": 18,
                "peerOptional": 0,
                "total": 577,
            },
        },
        "vulnerabilities": {
            "firebase-tools": package(
                "firebase-tools", ["node_modules/firebase-tools"], ["glob"], []
            ),
            "glob": package(
                "glob",
                [p + "glob" for p in parents] + ["node_modules/glob"],
                [
                    finding("glob", "3g3m-2fjr-6pw4", ">=9.0.0 <13.0.7"),
                    finding("glob", "ph72-6qx5-m2gq", ">=10.4.0 <=15.0.4"),
                    finding("glob", "w4g8-mp59-hhc3", ">=9.2.0 <15.0.14", "low"),
                    "minimatch",
                ],
                ["firebase-tools"],
            ),
            "minimatch": package(
                "minimatch",
                [p + "minimatch" for p in parents],
                [
                    finding("minimatch", "g3hv-75wg-m249", ">=7.0.0 <11.0.1"),
                    finding("minimatch", "c859-jr93-m5j4", ">=7.4.0 <=11.0.7"),
                ],
                ["glob"],
            ),
        },
    }


class Policy(unittest.TestCase):
    def setUp(self):
        self.report = fixture()
        self.rows = self.report["vulnerabilities"]
        self.glob = self.rows["glob"]
        self.lock = audit.check_files(audit.AUTH, audit.ROOT)
        self.meta = json.loads(
            (audit.ROOT / "tools/temporary-auth-review.json").read_text()
        )

    def evaluate(self):
        return audit.validate(audit.AUTH, self.report, 1, self.lock)

    def deny(self):
        with self.assertRaises((ValueError, KeyError)):
            self.evaluate()

    def test_exact_approval_and_multiple_findings(self):
        lines = self.evaluate()
        self.assertEqual(len(lines), 5)
        self.assertEqual(sum("temporary" in line for line in lines), 2)
        self.assertEqual(sum("14.0.9" in line for line in lines), 2)
        self.assertTrue(any("w4g8-mp59-hhc3 low" in line for line in lines))

    def test_unknown(self):
        self.glob["via"][1]["url"] = audit.PREFIX + "GHSA-xxxx-yyyy-zzzz"
        self.deny()

    def test_wrong_version(self):
        self.lock["node_modules/glob"]["version"] = "14.0.8"
        self.deny()

    def test_unexpected_path(self):
        self.glob["nodes"].append("node_modules/other/node_modules/glob")
        self.deny()

    def test_individual_severity(self):
        self.glob["via"][2]["severity"] = "moderate"
        self.deny()

    def test_changed_range(self):
        self.glob["via"][0]["range"] = "*"
        self.deny()

    def test_original_scope(self):
        lines = self.evaluate()
        for line in lines:
            if "original" in line:
                self.assertNotIn("14.0.9", line)
        self.rows["minimatch"]["nodes"].append("node_modules/minimatch")
        self.deny()

    def test_production(self):
        self.lock["node_modules/glob"]["dev"] = False
        self.deny()

    def test_frontend_never_inherits(self):
        with self.assertRaises(ValueError):
            audit.validate("frontend", self.report, 1, self.lock)

    def test_missing_advisory_is_not_resolution(self):
        self.glob["via"].pop(0)
        self.deny()

    def test_bad_totals(self):
        self.report["metadata"]["vulnerabilities"]["total"] = 0
        self.deny()

    def test_missing_evidence(self):
        del self.report["metadata"]
        self.deny()

    def test_expiry(self):
        for now in [
            END,
            END + timedelta(seconds=1),
            audit.APPROVAL - timedelta(seconds=1),
        ]:
            with self.assertRaises(ValueError):
                audit.check_window(self.meta, now)

    def test_active_boundaries(self):
        for now in [audit.APPROVAL, END - timedelta(microseconds=1)]:
            audit.check_window(self.meta, now)

    def test_missing_metadata(self):
        for key in self.meta:
            with self.assertRaises(ValueError):
                audit.check_window(
                    {k: v for k, v in self.meta.items() if k != key}, audit.APPROVAL
                )

    def test_no_renewal(self):
        self.meta["expires"] = "2027-01-31T04:24:10Z"
        with self.assertRaises(ValueError):
            audit.check_window(self.meta, audit.APPROVAL)

    def test_malformed(self):
        for data in [b"{", b'{"a":1,"a":2}', b"NaN"]:
            with self.assertRaises(ValueError):
                audit.decode(data)

    def test_command_failure(self):
        with (
            patch(
                "audit.subprocess.run",
                return_value=subprocess.CompletedProcess(
                    [], 2, json.dumps(self.report)
                ),
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(audit.main(), 1)

    def test_unavailable(self):
        with (
            patch("audit.subprocess.run", side_effect=FileNotFoundError),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(audit.main(), 1)

    def test_deduplicated_edges(self):
        for parent, child in [
            ("zip-stream", "archiver-utils"),
            ("exegesis-express", "exegesis"),
        ]:
            name = "node_modules/" + parent
            self.assertIn(child, self.lock[name]["dependencies"])
            self.assertNotIn(name + "/node_modules/" + child, self.lock)
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                folder = root / audit.AUTH
                folder.mkdir(parents=True)
                raw = (audit.ROOT / audit.AUTH / "package-lock.json").read_bytes()
                tree = json.loads(raw)
                del tree["packages"][name]["dependencies"][child]
                (folder / "package-lock.json").write_text(json.dumps(tree))
                with self.assertRaises(ValueError):
                    audit.check_files(audit.AUTH, root)

    def test_reporting(self):
        output = io.StringIO()
        with (
            patch(
                "audit.subprocess.run",
                return_value=subprocess.CompletedProcess(
                    [], 1, json.dumps(self.report)
                ),
            ),
            patch("audit.datetime", wraps=datetime) as dt,
            redirect_stdout(output),
        ):
            dt.now.return_value = audit.APPROVAL
            audit.audit(audit.AUTH)
        self.assertIn("accepted 5 resolved 0", output.getvalue())
        self.assertEqual(output.getvalue().count("CONDITIONALLY ACCEPTED"), 5)

    def test_invalid_scope(self):
        self.meta["scope"] = "production"
        with self.assertRaises(ValueError):
            audit.check_window(self.meta, audit.APPROVAL)

    def test_mixed_unapproved_output(self):
        self.glob["via"][2]["severity"] = "high"
        output = io.StringIO()
        with (
            patch(
                "audit.subprocess.run",
                return_value=subprocess.CompletedProcess(
                    [], 1, json.dumps(self.report)
                ),
            ),
            patch("audit.datetime", wraps=datetime) as dt,
            redirect_stdout(output),
        ):
            dt.now.return_value = audit.APPROVAL
            self.assertEqual(audit.main(), 1)
        self.assertIn("UNAPPROVED", output.getvalue())
        self.assertIn("GHSA-w4g8-mp59-hhc3", output.getvalue())
        self.assertNotIn("CONDITIONALLY ACCEPTED", output.getvalue())

    def test_tooling_empty_report_is_inconclusive(self):
        self.rows.clear()
        self.report["metadata"]["vulnerabilities"].update(moderate=0, total=0)
        with self.assertRaises(ValueError):
            audit.validate(audit.AUTH, self.report, 0, self.lock)

    def test_production_lock(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "frontend").mkdir()
            lock = {
                "lockfileVersion": 3,
                "packages": {
                    "": {},
                    "node_modules/firebase-tools": {"version": "16.0.1"},
                },
            }
            (root / "frontend/package-lock.json").write_text(json.dumps(lock))
            with self.assertRaises(ValueError):
                audit.check_files("frontend", root)

    def test_alternate_npm_parent_rollup(self):
        edges = {
            "archiver": ["archiver-utils", "zip-stream"],
            "archiver-utils": ["glob"],
            "zip-stream": ["archiver-utils"],
            "exegesis": ["glob"],
        }
        self.rows["firebase-tools"]["via"] += ["archiver", "exegesis"]
        for name, via in edges.items():
            self.rows[name] = {
                "name": name,
                "via": via,
                "isDirect": False,
                "severity": "moderate",
                "nodes": ["node_modules/" + name],
                "range": "synthetic",
            }
        for name, row in self.rows.items():
            row["effects"] = [n for n, r in self.rows.items() if name in r["via"]]
        self.report["metadata"]["vulnerabilities"].update(total=7, moderate=7)
        self.assertEqual(len(self.evaluate()), 5)

    def test_aggregate_edge_loss(self):
        self.glob["via"].pop()
        self.deny()


if __name__ == "__main__":
    unittest.main()
