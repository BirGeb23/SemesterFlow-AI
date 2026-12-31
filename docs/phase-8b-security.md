# Phase 8B Firebase CLI reassessment

**Decision A · Temporary acceptance.** On the reviewed baseline `a18f51a`, the owner accepted only GHSA-ph72-6qx5-m2gq and GHSA-w4g8-mp59-hhc3 on the three glob paths below for isolated, synthetic offline Auth development. The [original decision](phase-2-security.md) remains independent, unchanged and unrenewed. All five findings remain unresolved.

**Decision B · Audit guard.** The owner separately approved narrowly scoped matching in [tools/audit.py](../tools/audit.py). No change to the CI workflow, dependency versions, thresholds or application. Neither decision authorizes merging, real data or deployment.

The written attachment has no timestamp in its body. Its recorded filesystem creation and modification times both give **2026-12-31T04:24:10Z**, used as the approval record (December 30 at 23:24:10 EST). The exclusive 30-day deadline is **2027-01-30T04:24:10Z** (January 29 at 23:24:10 EST). Earlier termination conditions apply. No automatic renewal.

## Advisory inventory

Dates in 2026 distinguish the upstream publication shown on the GitHub advisory page from the global Advisory Database API's UTC `published_at`. Severity is GitHub's reviewed rating. The database timestamps for GHSA-ph72-6qx5-m2gq and GHSA-w4g8-mp59-hhc3 are 2026-12-30T21:25:41Z and 2026-12-31T00:30:44Z respectively. Both fall on December 30 in EST, at 16:25:41 and 19:30:44. These are distinct from upstream publication dates. The fresh npm report groups five distinct IDs into three moderate package entries, including the parent package.

| Scope and advisory | Upstream / database | Affected versions | First patches | Relevant condition and residual effect |
| --- | --- | --- | --- | --- |
| Prior · [GHSA-3g3m-2fjr-6pw4](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) · moderate | Oct 27 / Oct 30 | glob ≥9 <13.0.7 or 14.0.0–14.0.1 | 13.0.7 and 14.0.2 | Cancelling an asynchronous walk can leave background filesystem work running. Nested copies only. |
| Prior · [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) · moderate | Oct 27 / Oct 30 | minimatch ≥7 <11.0.1 | 11.0.1 | Untrusted patterns can amplify parsing work and exhaust resources. Nested copies only. |
| Prior · [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) · moderate | Nov 11 / Dec 1 | minimatch ≥7.4.0 ≤11.0.7 | 11.0.8 | Relying on escape for literal filenames can overmatch or omit files. Nested copies only. |
| New · [GHSA-ph72-6qx5-m2gq](https://github.com/advisories/GHSA-ph72-6qx5-m2gq) · moderate | Dec 14 / Dec 30 | glob ≥10.4.0 ≤15.0.4 | 15.0.5 | Disabling child matches can turn directory names into unintended filters. Descendants may be included or siblings suppressed. All three copies. |
| New · [GHSA-w4g8-mp59-hhc3](https://github.com/advisories/GHSA-w4g8-mp59-hhc3) · low | Dec 25 / Dec 31 | glob ≥9.2.0 <15.0.14 | 15.0.14 | Literal path prefixes can skip intermediate subtree exclusion checks when relying on childrenIgnored. All three copies. |

## Resolved dependency graph

All paths start at the private tools/firebase project and its sole direct dev dependency firebase-tools 16.0.1. Lockfile edges and installed npm tree agree.

- CLI → glob 14.0.9 → minimatch 11.0.31. Only the two new glob findings apply.
- CLI → archiver 7.0.1 → archiver-utils 5.0.2 → glob 10.5.0 → minimatch 9.0.9.
- CLI → archiver 7.0.1 → zip-stream 6.0.1 → the same archiver-utils subtree.
- CLI → exegesis 4.3.0 → glob 10.5.0 → minimatch 9.0.9.
- CLI → exegesis-express 4.0.0 → the same exegesis subtree.

Both nested subtrees carry all five findings. Direct minimatch 3.1.5, readdir-glob's 5.1.9 and superstatic's 11.0.31 are outside these minimatch ranges.

## Remediation order

1. The latest in-range glob versions are already installed. CLI requires ^14.0.6, archiver-utils ^10.0.0 and exegesis ^10.3.10. Both nested glob copies require minimatch ^9.0.4, already at the latest 9.0.9. No compatible transitive fix.
2. The registry maxima for archiver 7, zip-stream 6, archiver-utils 5, exegesis 4 and exegesis-express 4 match the versions above. No compatible parent update removes either affected subtree.
3. The [latest stable CLI release](https://github.com/firebase/firebase-tools/releases/tag/v16.0.1) and npm latest both identify 16.0.1. No supported newer stable CLI candidate was found.
4. No supported configuration was identified that removes these locked packages while preserving this workflow. A standalone distribution could still bundle affected code. Do not force versions or rely on packaging to prove remediation.

A future supported parent chain resolving **every** glob copy to a patched line such as [15.0.14](https://github.com/isaacs/node-glob/releases/tag/v15.0.14) with minimatch ≥11.0.8 could clear all five. Glob 15.0.5 alone leaves the low advisory open. Node 24 satisfies 15.0.14's runtime requirement, but parent compatibility remains unproven. Updating only the direct glob leaves all five in nested paths. A future CLI update should touch only the tooling pin and tooling lock, with Auth-only behavior expected to remain consistent subject to regression testing. No application manifest, production dependency, migration or deployment change is expected.

## Reachability and limits of evidence

Static inspection used installed source and repository configuration. No exploit, installation, CLI restart, export, login or file traversal experiment was performed.

- The [local command](local-development.md) starts only Auth for demo-semesterflow with updates disabled and project-scoped CLI configuration. The checked-in emulator configuration disables UI. The observed Auth listener was 127.0.0.1:9099. Import and export flags are absent. Loopback is accessible to other processes on the machine.
- In firebase-tools/lib/emulator/auth/server.js the Auth middleware supplies an in-memory controller map. In exegesis/lib/options.js only a string controller location enters controllers/loadControllers.js and its synchronous glob. Registration and sign-in use JSON against a fixed emulator endpoint in backend/app/integrations/firebase.py. Deletion passes a UID to the Admin emulator client. No mapping from synthetic identity or academic fields to filenames, patterns or controller directories was found.
- archiver-utils/file.js uses synchronous glob for wildcard expansion. No archive creation was identified in this Auth path. The CLI's direct glob sites include app discovery, listFiles, Data Connect and framework handling. listFiles follows links and includes dotfiles. Do not enable these workflows. Glob defaults to including children. No explicit disabling, custom childrenIgnored callback, abort-driven traversal, hostile pattern source or escape-based filtering was identified in the inspected Auth path. Loading a library alone does not show that these operations run.
- A local npm ci can fetch registry content and run lifecycle scripts. The tooling lock flags re2 and protobufjs. Native binary download or build and postinstall are independent trust boundaries. No advisory-specific invocation was established there. Static review cannot prove all dynamic paths absent. The CLI is not a filesystem sandbox. A changed working directory, symlink, untrusted project tree or future feature could expose files readable by the OS user. Network isolation of the listener does not establish zero outbound CLI traffic.
- Hosted quality audits lockfiles using npm audit with package-lock-only and ignore-scripts. It does not install or launch the CLI. Frontend npm ci is separate. Database CI uses isolated PostgreSQL. Hosted C stays disabled. Production npm inspection and 15 existing Next traces excluded firebase-tools, glob, minimatch and tar. No production deployment was examined. Frontend audit was clean and uv audit found no known issues across 65 backend packages. No affected flow from real student information or credentials was identified. This review used public package metadata and synthetic-only project evidence, with zero model requests or provider spend.

## Enforced controls and earlier termination

**Automated at each audit invocation.** The [decision metadata](../tools/temporary-auth-review.json) must match the two IDs, approved scope and fixed UTC interval. The guard checks the local runner clock. SHA-256 pins cover the full reviewed tooling manifest, lock and emulator configuration, including deduplicated edges. Any change, even reformatting, requires review. Tooling nodes must remain development-only. The frontend rejects production glob, minimatch or firebase-tools and receives no advisory exceptions.

npm aggregates versions under package names. The guard checks individual URL, severity and range against the reviewed version-to-path mapping, then checks the aggregate node union, links, package severity and counts. It recognizes only the reviewed three- or seven-entry parent rollups. The earlier glob exception excludes 14.0.9. An aggregate moderate label cannot hide an individual low-to-moderate increase. Missing IDs, invalid metadata, mismatched paths, unsupported output or failed commands require review. Disappearance alone never establishes resolution. A successful audit still prints all five IDs, paths, individual severities and zero verified resolutions.

**Owner and maintainer review.** End the temporary decision immediately upon a verified compatible upstream fix, relevant version or path change, advisory severity or exposure change, workflow expansion or next phase review, whichever precedes the deadline. Stop relying on it and require a new explicit security decision. Reassess supported releases before 8B closure and at the next phase review. A previous green check cannot establish continued validity after expiry. Rerun before merge. Revisit security independently before deployment or onboarding.

The guard cannot continuously monitor releases, phase transitions, credentials, runtime arguments, OS isolation, artifact contents or actual filesystem inputs. Verify trusted single-user development, synthetic identities and coursework only, demo-semesterflow, Auth only at 127.0.0.1:9099 and disabled UI. Prohibit production credentials, real documents, untrusted trees or links, import/export, archives, deployments and additional services. Keep tooling out of production and hosted C disabled. Stop the emulator after use. Residual filesystem and installation risks described above remain.

## Verification record

Run `python3 -B tools/test_audit.py -v` for the 27 offline tests, then `python3 tools/audit.py` separately for live metadata. Both passed locally. Synthetic checks cover the exact approvals, original scope, changed range, path, version, aggregate links, severity, duplicate and malformed JSON, missing evidence, failed execution, expiry boundaries, deduplication, production exposure and reporting. The unchanged hosted workflow runs the real guard. The synthetic test suite was run locally.

Current installed npm graph matched the locked tree. The initial guard rejected the new advisories. The approved guard reported five conditional findings, zero verified fixes and zero unapproved findings. The frontend npm audit and backend uv audit (65 packages) were clean. A fresh isolated Next build used the reviewed tracked frontend and a copy of installed dependencies. All 15 traces and the production npm tree excluded the affected tooling. The changed-path credential pattern scan found no matches.

Verified the existing startup log for the approved Auth-only demo command, readiness, current loopback listener and HTTP response. Preserved the running instance and its synthetic accounts. No restart or reinstall. The identity, sessions and academic suites passed 147 tests including sign-up, login, logout, erasure, CSRF, ownership, revocation and interrupted proposals. These overlap earlier totals. No browser or memory rerun. The successful maximum-workload 32 MiB trace remains unverified under the separate offline decision.
