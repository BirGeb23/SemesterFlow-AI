# Phase 2 security review

Scope is local, synthetic-only identity and storage. See the [privacy policy](privacy.md), [test evidence](phase-2-verification.md) and [Mac setup](local-development.md). No deployment or production identity configuration was reviewed or enabled.

## Temporary owner acceptance · December 22, 2026

The owner conditionally accepted only the three moderate advisories listed below for the current development stage. The seven npm findings remain open and visible. The pre-merge audit confirmed the same affected versions and paths, limited reachability and lack of a compatible fix. In this workflow the low expected exposure supports temporary acceptance. This decision grants no permanent exemption.

Use only the local Auth emulator in a trusted isolated environment with exclusively synthetic accounts and data. Retain all mitigations below. No production authentication, deployment or real student onboarding is authorized. Keep the CLI and affected paths out of production dependencies and deployment artifacts. The local build traces and runtime trees were checked again before merge. No production artifact exists.

Reassess at the start of **every subsequent development phase**, whenever compatible patches become available, whenever affected dependencies or development workflows change, and before production authentication, deployment or real student onboarding. Repeat both audits and dependency path checks, verify artifact boundaries, reevaluate reachability and record the result. Apply compatible fixes with regression coverage. Stop relying on this decision if any condition fails or a new material finding emerges. Report it to the owner before proceeding.

## Application dependency and artifact boundary

On December 22, 2026 the fresh tooling audit still reported seven moderate package entries and the frontend audit reported zero. Registry checks still showed firebase-tools 16.0.1, glob 10.5.0 and minimatch 9.0.9 as the latest CLI and applicable nested major versions. All three advisories below are moderate and affect both development-only paths. No compatible update was available.

- In frontend, `npm ls --omit=dev firebase-tools glob minimatch archiver archiver-utils zip-stream exegesis` returned an empty tree. In backend, `uv tree --frozen --no-dev` includes the Python Firebase Admin SDK. It has no Node CLI dependency.
- Nine Next.js production file traces contained 1,254 distinct file references. None referenced the CLI, either affected path or tools/firebase. A supplementary search across 180 generated JS and JSON files outside the build cache found no CLI path or affected package version marker.
- These checks cover the current application dependencies and local build output. No deployment package, image or production environment exists to inspect. Future packaging should allowlist application outputs, exclude tools/firebase and local development directories, then verify the actual artifact before release.

## Findings corrected

- Reauthentication previously left the earlier five-minute deletion authorization usable after an incorrect identity was supplied. A rejected or unavailable provider exchange now clears that grant in a committed transaction. The integration test confirms deletion is refused until successful reauthentication.
- Emulator configuration previously allowed arbitrary explicitly configured frontend origins. It now limits them to localhost, IPv4 loopback and IPv6 loopback. Production still rejects the emulator.
- The CSRF endpoint previously reflected arbitrary cookie contents. It now replaces malformed values, and mutations require a 43-character base64url token, matching header and exact configured Origin. Successful authentication rotates the CSRF cookie and session.
- The browser test for logout matched text in a warning as well as the button. It now selects the exact button by accessible name. The invalidation, return login and permanent deletion assertions remain in place.

## Review evidence and boundaries

FastAPI uses the demo project's loopback Firebase REST exchange and Admin SDK verification. It checks UID, audience, email, expiry and disabled or revoked identities. Emulator tokens are for isolated local use only. The emulator has administrative endpoints accessible to local processes. Use a trusted single-user host, no forwarded ports, no production project or credentials and synthetic accounts only.

Only session digests are stored. The session cookie is host-only, HttpOnly and SameSite=Lax with Secure for HTTPS. Local HTTP and cookies shared across ports require trusted local processes. The owner comes from the session. Tests exercised two independent accounts, denied foreign IDs, invalid and replayed cookies, idle and absolute cutoffs, logout, rollback and cascading deletion. The real-process restart check looked for the generated password, raw session and email in that account's mapped records, captured Uvicorn output and Firebase CLI debug log. No matches were found. Provider tokens are transient. The schema contains no password, email or provider token columns. A tracked-file and client bundle pattern check found no matching credentials. These checks cannot guarantee secrecy in external tools, debugging modes or browser password managers.

The single-process limit is 30 authentication attempts per rolling minute and resets on restart. Duplicate registration and incorrect credentials have the same generic error. Registration success still differs from a duplicate, so account existence cannot be fully hidden with immediate sign-in. Do not enable production enrollment with these controls. Operational limits include local HTTP, in-memory provider accounts, no distributed throttling, and no protection from a malicious local administrator. Cleanup runs at startup and hourly while serving. See [retention rules](privacy.md) for downtime and orphaned test data.

## Firebase CLI dependency audit

Reproduce from the checkout root with the selected Node 24 runtime.

```sh
(cd tools/firebase && npm ci && npm audit --json)
(cd tools/firebase && npm ls archiver archiver-utils zip-stream exegesis exegesis-express glob minimatch)
(cd tools/firebase && npm view firebase-tools version && npm view glob@10 version && npm view minimatch@9 version)
(cd frontend && npm audit --json)
```

The Firebase audit returned seven moderate package entries, zero high or critical. The frontend audit returned zero known findings at review time. These results cover their respective npm trees only. The seven Firebase entries represent three advisories propagated through the two paths below.

| Advisory | Affected installed package | First patched version | Reachability in the Auth-only command |
| --- | --- | --- | --- |
| [GHSA-3g3m-2fjr-6pw4](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) · CVE-2026-118773 | glob 10.5.0 | 13.0.7 | Continued asynchronous traversal after cancellation. Both inspected callers use synchronous matching. |
| [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) · CVE-2026-118764 | minimatch 9.0.9 | 11.0.1 | Resource exhaustion from expensive patterns. No route from submitted account fields to filesystem patterns was identified. |
| [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) · CVE-2026-140006 | minimatch 9.0.9 | 11.0.8 | Inaccurate escaped literal matching. No use of escape on user input was identified in these callers. |

All paths are development-only. The sole direct dependency is firebase-tools 16.0.1. Everything beneath it is transitive. Both paths end in glob 10.5.0 → minimatch 9.0.9.

- **Archive path** — firebase-tools → archiver 7.0.1 → archiver-utils 5.0.2 → glob. A second edge passes through zip-stream 6.0.1 before archiver-utils. The documented command performs no packaging or deployment. The file expansion helper uses glob.sync.
- **Controller path** — firebase-tools → exegesis 4.3.0 → glob. The CLI also references exegesis through exegesis-express 4.0.0. The Auth server supplies an object of controllers in firebase-tools/lib/emulator/auth/server.js. The filesystem loader in exegesis/lib/controllers/loadControllers.js uses glob.sync for folder input. The presence of the module does not imply the vulnerable operation runs.

The flagged packages are firebase-tools, archiver, archiver-utils, zip-stream, exegesis, glob and minimatch. The CLI's separate glob 14.0.9 installation does not replace either nested version. The inspected parents require glob ^10.0.0 and ^10.3.10, whose resolved dependency requires minimatch ^9.0.4. The latest available versions in those major lines were 10.5.0 and 9.0.9. No compatible in-range patch was found. The registry's current firebase-tools version was 16.0.1. npm proposed a major downgrade to 13.11.2. No downgrade, forced fix, override or suppression was applied.

**Assessment** — Low expected exposure in the fixed local Auth-only workflow, with seven moderate findings outstanding. This is a scope-specific judgment based on code inspection. Untrusted checkout contents, archive commands, user-supplied glob patterns or changes to controller discovery would change the assessment. Keep tooling isolated, run only from a trusted checkout, avoid archive and deploy commands, stop the emulator after use and rerun the audit before any CLI upgrade or workflow expansion. Prefer a compatible upstream CLI release updating both dependency chains. Recheck both lockfile paths and run all authentication tests before adoption.

## Phase 3 reassessment

Before implementation and at handoff, the separate frontend and CLI audits reported zero and seven moderate entries respectively. The three distinct advisories, patched major lines and paths above remain applicable. The initial registry and source review found no compatible patch or new material exposure. Auth-only controller objects and synchronous archive helpers remain outside the affected behavior identified above. Keep the existing temporary decision within its original triggers and scope. Recheck before any further phase or workflow change.

The frontend runtime dependency query was empty for the affected packages. Each final Next build directory had 14 file traces with 879 distinct resolved references and no CLI or affected package paths. Staged repository and browser JavaScript credential pattern scans found no matches. These checks cannot prove the absence of all secrets. GitHub compares both lockfiles using npm audit with package-lock-only and ignore-scripts. Hosted jobs never install the isolated CLI tree. No production artifact was created or deployed.

## Phase 7A pre-merge reassessment

December 27, 2026. Fresh npm audits found zero frontend issues and the same seven moderate tooling entries from the three accepted advisories. Both paths through archiver-utils and exegesis still resolve glob 10.5.0 and minimatch 9.0.9. Registry checks found no newer compatible releases or CLI beyond 16.0.1. The loopback Auth emulator on 127.0.0.1:9099 uses no deployment, archive creation or user-controlled glob workflows. No exposure change identified. The frontend production tree and 15 local Next.js build traces contained no affected paths. The backend uses the Admin SDK and uv audit reported no known issues among 65 packages. No deployment artifact was produced. The changed-path credential pattern scan was clean. The original conditions and reassessment triggers continue unchanged. Hosted Stage C remains disabled.

### Phase 8A reassessment

System npm 11.11.0 also reports exegesis-express 4.0.0 via the already documented deduplicated exegesis 4.3.0 edge. The pinned Node 24 environment (npm 11.21.3) reports seven moderate entries. Both report the same three advisories. The guard remains unchanged. Lockfiles, reachable behavior and conditional boundaries remain unchanged. Registry latest CLI and compatible glob and minimatch still 16.0.1, 10.5.0 and 9.0.9. Frontend production tree and 15 baseline traces excluded the affected tooling. Frontend audit clean, uv audit clean across 65 packages. Continue isolated loopback synthetic Auth only.

### Phase 8A closure

Fresh audit data added GHSA-p9q2-3w37-w9wr (minimatch in TypeScript ESLint and in Firebase tooling under glob and superstatic) and GHSA-q375-c72j-q2hj (tar in the CLI). In-range lockfile updates selected minimatch 11.0.31, its existing helper @isaacs/nonrecursive-glob-match 1.1.14 and tar 8.2.3. No manifest, runtime, override or audit policy changes. Clean installs on Node 24.24.0 and npm 11.21.3 verified installed versions. Frontend including development dependencies and backend audits were clean. No affected tooling appeared in the frontend production tree or 15 fresh build traces.

The CLI audit returned to seven moderate entries from the original three advisories. Neither new finding remains. The previously documented npm parent-count difference does not account for new advisory IDs. Only the original conditional acceptance continues. CLI 16.0.1 with the patched tree passed synthetic registration, sign-in and deletion on a separate 127.0.0.1 emulator. The existing local emulator was left running to preserve in-memory accounts. Restart it normally after testing to load refreshed files. No production use, real identities, packaging or deployment.
