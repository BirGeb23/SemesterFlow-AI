# Phase 8B · Student-requested offline drafts

Offline engineering accepted by the owner, effective on merge of [PR #14](https://github.com/BirGeb23/SemesterFlow-AI/pull/14). The owner accepted 8A through PR #13. The starting branch matched main at `47d781736c7baa236272abd1914aa1e524169a2f`, with [hosted A and B](https://github.com/BirGeb23/SemesterFlow-AI/actions/runs/52674420031) green. The limited exception was recorded in `34d8941` before implementation. No dependency, schema, deployment, provider or calendar changes.

## Owner acceptance of the personal review

The owner formally accepted all three scenarios on the application reviewed at `aa7c796`. **22/22 passed, zero failed, zero pending.** These are owner observations, separate from the 391 automated executions. Repeat only if a material application change invalidates them.

| Scenario | Result | Checks confirmed by the owner |
| --- | --- | --- |
| Schedule proposal | 8/8 | Created Laboratory with 90 minutes, configured availability before the deadline, checked scope and created a draft, saw 90 known minutes, saw no automatic progress, saw no automatic activation, recovered it after reload using Find recent drafts, activated manually. |
| Academic Recovery Mode | 8/8 | Removed morning availability, selected Availability changed, checked scope and generated alternatives, saw the original remain active, confirmed 90 minutes remaining, rejected without replacement, regenerated and approved one option, verified that option after reload. |
| Unknown workload and partial approval | 6/6 | Created Reading without an estimate, requested a draft, saw unknown workload, saw unresolved work, verified acknowledgement was required, rejected without changing the active plan. |

## Formal offline engineering acceptance

The owner accepted the five offline reads and two student-requested draft tools at `097139505a667882802d84563c6a81a529fec751`. This includes the existing-schema checkpoint, explicit consent, ownership, transaction integrity, cancellation, rollback, restart reconciliation, independent validation and preservation of academic state. The acceptance matrix below records the original 391 executions. The 660 warm benchmark requests, 22 personal checks, 27 guard tests and 147 backend regressions remain separate. The latter overlap prior coverage. The owner also accepted the fresh build, production dependency and trace exclusions and [hosted A and B](https://github.com/BirGeb23/SemesterFlow-AI/actions/runs/52901552701).

Closure checks repeated the guard tests, live audits, dependency and artifact checks, supported-release review and schema-head verification. Application sources, manifests, lockfiles and workflows were unchanged. See [the security record](phase-8b-security.md) for the inferred attachment timestamp and earlier termination rules. No compatible fix was found at review. A green run represents policy compliance only. The next phase review terminates the temporary approval even before the maximum date. Do not rely on the calendar check alone. The original three advisories retain their own conditions.

The offline memory limitation remains accepted only within its recorded scope. Revisit a successful full 32 MiB trace before release. Neither Phase 7 nor final Phase 8 is complete.

## Try it locally

Use the [local services](../README.md) with a single API process. Open [registration](http://localhost:3000/register). Use a new synthetic account such as `draft-review-821@example.test` with a unique local password. Set UTC, 240 minutes daily, session lengths 25 / 50 / 90 minutes and a 10-minute break. The normal app uses the real clock.

1. Create Spring, January 1 through May 1, 2027, course Science and assignment Laboratory. Set 90 minutes and a confirmed deadline of Monday January 11, 2027 at 15:00 UTC. Add Monday availability 09:00–15:00 effective January 11. Use this date when January 11 falls inside the next 14 days. Otherwise substitute tomorrow, its weekday and a term covering tomorrow for every step.
2. On Schedule set Planning horizon to include the target day (two days for tomorrow). Choose **Check draft scope**. Expect 90 known minutes, no unknown estimate and no active plan. Cancel and verify Find recent drafts shows nothing. Check again and select **Create schedule draft**. If the minute changes, check the scope again. Expect 90 planned minutes and zero logged. Reload and use **Find recent drafts** to reopen it. Only **Activate schedule** makes it current.
3. Move availability on that date to 11:00–15:00. Reload Schedule, retain the horizon and select **Recovery · Availability changed**. Check the scope and choose **Create recovery drafts**. Expect an outdated baseline, 90 minutes remaining, zero logged and no replacement work before 11:00. Identical options collapse into one. **Reject options and keep current plan** preserves the original. Repeat with a fresh request and approve a chosen option. Reload and verify that only that plan is active, siblings are closed and actual work remains zero.
4. Add an assignment called Reading due the same afternoon without an estimate. Request Study schedule again. Expect uncertainty and a partial preview requiring acknowledgement before activation. Reject the preview. A placement gap alone cannot prove infeasibility. Erase only the disposable account when finished.

The automated missed-session example uses January 11, 2027, 08:00 UTC, the preferences above and a one-day manual preview. At 11:00 with zero logs, 90 minutes remain. The backend test checks rejection and subsequent application. Chromium exercises the missed-time disclosure and handoff using the shared browser fixture's 480-minute cap. Only the E2E factory accepts the simulated clock header. Neither the personal app nor authentication time is frozen.

## Contracts and permissions

The two scripted Gemini-shaped calls have a short correlation ID, a closed name and strict arguments. Unknown fields are refused. No natural-language prompt, identity, approval, target URL or credential belongs to this interface.

| Name | Arguments | Maximum effect |
| --- | --- | --- |
| generate_schedule | days, integer 1–14 | One owner draft and associated study sessions. Base may be null. |
| generate_recovery_plan | days as above and reason missed, availability, effort, deadline or multiple | Requires an active owner plan. One event with zero, one or two distinct validated alternatives. Zero offers no application. |

Under `/api/v1/agent`, the unchanged 8A mock dispatcher permits up to five reads. The panel reads workload and deadline evidence. The proposal controller is separate. Writes require the server session, approved origin and CSRF pair.

1. POST `proposal-scope` with the call, revision, active base and Idempotency-Key. FastAPI binds the owner, session, operation, timezone, context digest, clock and exact payload to a random ticket. No draft is created. The UI exposes the facts and scope. Neither the correlation ID nor a browser gesture authorizes a write.
2. Only a separate student POST to `proposal-intents` submits the exact scope with that operation key. Check committed keys in both tables first. A matching replay returns the current receipt without generation, including expired or decided states while retained. Mismatched payloads or namespaces conflict. Fresh work consumes one ticket. The tab stores keys only in memory.
3. Capture a snapshot and risk evidence, release the initial lock, run the existing deterministic engine or recovery comparison and independently validate each result. Reacquire session and owner locks, check revision, base, engine, timezone, time, locks, reservations and digest again. Insert all rows and publish once. Check cancellation before capture, after calculation, before inserts and before commit. Earlier interruptions cancel or roll back. A lost acknowledgement invalidates the connection and triggers a fresh authenticated lookup. Never compensate by deleting a committed draft.
4. POST `proposal-status` with operation and name is read-only. Missing evidence can mean in flight or unknown. The UI checks after 1, 2 and 4 seconds without resubmitting. After reload, GET `recent-drafts` recovers outstanding assisted groups. An interrupted uncommitted grant is lost on restart. Reconcile before a new deliberate action.
5. The trusted receipt carries type, ID, digest, expiry and state. The separate summary contains revision, horizon, zone, assessment time, known and unknown work, risk evidence and bounded alternative metrics. Authenticated detail views supply full previews. Only existing student routes with digest, decision key, fresh evidence and any required partial acknowledgement can decide. Existing expiry, seven-day cleanup, historical retention and erasure continue unchanged.

One owner worker, two process slots shared with manual previews, six assisted starts per rolling minute, one pending scope per owner, 64 globally and 60 seconds maximum. A new check replaces the prior scope. Four unresolved unexpired assisted groups per owner bound clutter while allowing multiple comparisons. Each recovery event counts once. Resolve or wait for expiry, without evicting other drafts. Request, summary and handoff caps are 4, 16 and 32 KiB. Statement and lock timeouts are 1.5 s and 500 ms. Computation and total budgets are cooperative at 3 and 5 s. A worker remains occupied until settlement. A single process is required. Restart clears volatile admission state. Persistence alone cannot establish uncommitted intent.

## Engineering evidence

The initial 15-case checkpoint ran before the UI. It covered owner isolation, replay and collisions, both atomic writes, fault injection, process restart and manual compatibility. The expanded suite includes a 20-client same-key race, a lost commit acknowledgement, stale revision and replaced base, cancellation, invalid projection, real emulator sessions, revocation and erasure during computation. Exact table comparisons include existing locks and work logs. Only draft versions, linked study sessions and the applicable recovery event may be added. Authentication activity is checked separately. No model decision route exists.

## Proposal performance

macOS 27.0.1 arm64, Python 3.13.5, PostgreSQL 17.12, Node 24.24.0. Run from backend with `PYTHONPATH=tests:. uv run --frozen python benchmarks/proposals.py normal stress examples concurrent segments` on the synthetic test database. Use no parallel writers to that database. Fixed January 11 inputs, deterministic task indices and fresh UUIDs. Each cell uses six owners, one first call, 30 warm unique operations, then a separate memory trace. Student rejection between trials keeps valid admission rules. Stored proposal content digests matched on repeated successful calculations for each unchanged owner. No cross-owner digest equality is assumed.

All times are milliseconds. Request measures in-process FastAPI TestClient to PostgreSQL through response serialization with a fixture identity. It excludes scope preparation, external network and emulator latency. Status is a separate read. Stage columns give nearest-rank warm p95. Engine includes its own checks, validation is the extra independent pass, store covers version and session persistence, commit is separate. The request includes event work and all other overhead. Bytes are maximum warm trusted responses. Stress adds 128 rules, 512 adjacent essential commitments and 512 synthetic elapsed reservations at 100 tasks. Example cases are small one-day fixtures. Outside means a protected session beyond the requested horizon, with no actionable option.

| Tool and tasks/days | First | Median | p95 | Max | Scope | Engine | Validate | Store | Commit | Status | Peak KiB | Bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Schedule 10/7 | 30.35 | 27.28 | 31.22 | 31.52 | 16.1 | 2.64 | 2.14 | 2.92 | 0.94 | 3.83 | 1470.5 | 508 |
| Recovery 10/7 | 38.99 | 34.74 | 40.72 | 40.96 | 15.3 | 5.68 | 2.29 | 2.58 | 1.1 | 3.44 | 1506.0 | 513 |
| Schedule 10/14 | 40.36 | 37.59 | 40.96 | 41.09 | 15.47 | 5.78 | 5.05 | 3.23 | 0.98 | 3.73 | 1646.2 | 509 |
| Recovery 10/14 | 50.69 | 48.55 | 52.56 | 52.85 | 15.05 | 12.14 | 5.06 | 2.62 | 1.22 | 3.38 | 1679.3 | 514 |
| Schedule 50/7 | 36.95 | 35.94 | 40.34 | 40.51 | 17.7 | 5.61 | 1.61 | 5.3 | 1.56 | 4.53 | 1633.0 | 555 |
| Recovery 50/7 | 55.03 | 49.83 | 58.69 | 106.1 | 16.62 | 12.19 | 1.5 | 5.26 | 3.06 | 3.94 | 1754.1 | 561 |
| Schedule 50/14 | 50.9 | 51.4 | 56.16 | 57.68 | 17.14 | 12.44 | 3.45 | 7.39 | 4.69 | 4.7 | 1816.7 | 511 |
| Recovery 50/14 | 81.04 | 79.12 | 83.45 | 83.7 | 16.18 | 29.95 | 3.45 | 7.88 | 5.46 | 4.08 | 1968.7 | 517 |
| Schedule 100/7 | 48.82 | 44.89 | 47.75 | 48.33 | 17.86 | 9.27 | 1.59 | 6.52 | 3.34 | 4.62 | 1828.1 | 555 |
| Recovery 100/7 | 74.63 | 56.69 | 69.59 | 69.61 | 17.94 | 25.8 | 2.01 | 3.57 | 0.59 | 7.31 | 2017.1 | 561 |
| Schedule 100/14 | 68.3 | 64.63 | 78.72 | 132.39 | 20.11 | 33.96 | 5.49 | 5.71 | 0.74 | 5.97 | 2015.5 | 556 |
| Recovery 100/14 | 114.0 | 111.69 | 127.56 | 172.44 | 15.99 | 74.69 | 3.9 | 7.86 | 2.0 | 4.57 | 2242.8 | 562 |
| Schedule 100/7 stress | 281.32 | 282.12 | 328.57 | 383.66 | 84.63 | 22.47 | 5.19 | 18.2 | 1.49 | 8.19 | 4176.9 | 555 |
| Recovery 100/7 stress | 433.1 | 387.99 | 441.05 | 449.43 | 83.92 | 54.15 | 5.09 | 14.29 | 2.12 | 5.76 | 4939.8 | 561 |
| Schedule 100/14 stress | 328.84 | 327.33 | 370.66 | 373.62 | 118.82 | 51.42 | 11.02 | 16.05 | 1.6 | 7.55 | 4781.2 | 511 |
| Recovery 100/14 stress | 531.91 | 486.65 | 533.27 | 535.95 | 103.96 | 151.37 | 12.44 | 17.0 | 2.97 | 7.09 | 5601.7 | 517 |
| Schedule complete | 17.45 | 15.02 | 18.59 | 19.05 | 6.26 | 0.19 | 0.1 | 1.18 | 0.73 | 3.71 | 116.3 | 506 |
| Schedule partial | 16.42 | 14.78 | 18.08 | 18.17 | 5.68 | 0.2 | 0.09 | 1.4 | 0.67 | 3.89 | 115.7 | 535 |
| Schedule unknown | 18.43 | 17.06 | 19.79 | 20.75 | 7.89 | 0.2 | 0.11 | 1.33 | 0.72 | 4.87 | 117.1 | 530 |
| Schedule locked | 17.61 | 16.5 | 17.78 | 20.82 | 6.19 | 0.19 | 0.09 | 1.28 | 0.84 | 3.2 | 112.7 | 506 |
| Recovery outside | 17.67 | 15.75 | 22.31 | 24.33 | 5.64 | — | — | — | 0.43 | 3.29 | 110.0 | 447 |
| Recovery siblings | 22.74 | 20.25 | 22.49 | 24.11 | 6.2 | 0.43 | 0.2 | 2.53 | 1.14 | 3.36 | 144.3 | 605 |

All 660 warm requests completed. Schedule p95 limits were 250/500/1000 and recovery limits were 400/800/1500 at 10/50/100 tasks. Maximum status p95 was 8.186 against 250. Peak allocation limit is 32768 KiB. Full tracing did not complete on the 14-day recovery stress case. Its peak above covers the attempt through rollback only.

Final separate traced trials slower than the warm thresholds included Schedule 10/14 473.6, Recovery 10/14 633.8, Schedule 50/14 569.5, Recovery 50/14 994.8, Schedule 100/14 1122.5, Recovery 100/14 1738.9, Schedule 100/7 stress 2634.7, Recovery 100/7 stress 3885.2, Schedule 100/14 stress 3989.6, Recovery 100/14 stress 5960.2 (409 rollback).

Initial ordinary separate traced trials slower than the warm thresholds included Schedule 10/14 449.1, Recovery 10/14 653.1, Schedule 50/14 573.7, Recovery 50/14 1047.6, Recovery 100/14 1772.4.

Initial stress separate traced trials slower than the warm thresholds included Schedule 100/7 stress 2604.0, Recovery 100/7 stress 4028.2, Schedule 100/14 stress 3960.0, Recovery 100/14 stress 5733.8 (409 rollback).

Schedule p95 for 30 accepted owner pairs was 235.2 against 2500. At 4 clients, 2 busy replies took at most 22.6 against 500. At 8 clients, 6 busy replies took at most 58.1 against 500.

Recovery p95 for 30 accepted owner pairs was 275.1 against 2500. At 4 clients, 2 busy replies took at most 11.7 against 500. At 8 clients, 6 busy replies took at most 24.8 against 500.

The full memory trace added enough CPU cost to trip the existing cooperative limits on maximum recovery. An exploratory comparison-only trace also rolled back (3605 ms). Four complementary probes kept every guard enabled and completed with matching content. Observed peaks for capture including scope, routine allocation, deadline allocation and the remaining validation/write path were 6208.8, 2174.0, 120.6 and 2163.1 KiB. Their sum of 10666.6 KiB is supporting evidence, not a single successful end-to-end peak measurement. The corresponding request times were 2313, 2180, 1667 and 1607 ms. Keep full-trace verification open. No production scaling or live Gemini inference follows from these measurements.

A fragmented stress seed with one-minute windows hit the existing scheduler's complexity guard before the initial plan could be created. It is excluded from timings. The adjacent-commitment case preserves the requested counts. An initial two-client harness incorrectly shared the final fixture identity, producing one 401 and one 200. The corrected run resolved the principal from each client's application. Saturation holds the two workers briefly to ensure overlap. Expected 429 responses created no drafts. No unknown outcomes or unsafe writes were observed in the corrected benchmark.

Separate historical harnesses ran with unchanged limits. Across six cells the maxima were 23.53 ms for scheduling, 3.81 ms for validation, 0.458 ms for risk and 49.01 ms for recovery. The 30-trial offline syllabus preview and confirmation p95 values were 29.49 and 54.53 ms.

## Focused memory follow-up

One paired pass used the existing PostgreSQL test fixture `dataset(100, 14, True)` with 128 rules, 512 commitments and 512 reservations. Both operations used the same synthetic owner, fixed clock, active base and missed reason with distinct keys and scopes. A transparent observer retained comparison inputs and outputs. The test client uses fixture identity. Scope preparation, garbage collection, table snapshots, status and deliberate rejection were outside the measured POST. The ordinary application timeouts and transaction checks remained enabled.

| Intent POST | Duration | Outcome | Table changes before any student decision |
| --- | ---: | --- | --- |
| Untraced control | 479.213 ms | HTTP 200, confirmed by status, then rejected separately | One event, one draft and 104 sessions added. All pre-existing rows preserved. |
| One-frame Python tracemalloc, immediately before request through response | 5967.655 ms | HTTP 409, rolled back | No changes in any mapped table. |

The snapshot, prior sessions, risk input and full deterministic choices compared equal. Tracing took about 12.45 times as long in this pair. The peak was 5,748,687 bytes (5.48 MiB) through rollback, with 743,307 bytes still traced at return. No excessive allocation was observed. The successful persistence and response path was not fully traced. Python tracing excludes native and PostgreSQL memory. The two earlier timeouts and 10,666.6 KiB segmented sum above remain separate evidence.

**Owner decision** — Conditional acceptance applies only to the instrumentation limitation in isolated synthetic offline development. The successful end-to-end 32 MiB requirement remains formally unverified. Revisit it before production release on the original maximum workload with unchanged safeguards. The focused backend regression passed 52 cases. The original automated totals stand without adding reruns.

## Security and scope

See the [five-advisory reassessment and approved boundaries](phase-8b-security.md).

**Historical audit failure before the two new decisions.** The previous results below apply to the original review. The unchanged CLI lock now reports two additional glob advisories affecting direct 14.0.9 and nested 10.5.0 under archiver-utils and exegesis. [GHSA-ph72-6qx5-m2gq](https://github.com/advisories/GHSA-ph72-6qx5-m2gq) concerns incorrect child filtering (moderate, patched in 15.0.5). [GHSA-w4g8-mp59-hhc3](https://github.com/advisories/GHSA-w4g8-mp59-hhc3) concerns ignored directory traversal (low, patched in 15.0.14). Neither fix fits the locked major ranges. No affected file-selection workflow was identified in local synthetic Auth use. Fresh production tree and 15 trace checks excluded the tooling. Frontend and backend audits remain clean. The original exception cannot cover these additional IDs. The owner separately authorized the temporary decision and exact guard matching documented above.

### Original audit

The frontend lockfile audit was clean. The backend audit found no known vulnerabilities in 65 packages. The isolated Firebase CLI 16.0.1 tree retained seven moderate entries from three previously accepted advisories. Glob 10.5.0 has GHSA-3g3m-2fjr-6pw4. Minimatch 9.0.9 has GHSA-c859-jr93-m5j4 and GHSA-g3hv-75wg-m249. No new exposure was identified. Preserve [the conditional restrictions](phase-2-security.md), loopback Auth Emulator only, synthetic inputs and no deployment or use with untrusted file trees. The production npm tree and 15 fresh Next build traces excluded firebase-tools, glob, minimatch and tar. No dependency or lockfile changes. No provider transport, external model requests or expenditure.

Phase 7B remains deferred. Phase 7C and final Phase 7 and 8 acceptance remain open. Preserve parser containment and ingestion review, independent label adjudication, genuinely unseen evaluation, developer and audience eligibility, provider privacy, actual extraction and decomposition evaluation, separate financial authorization and final integration review. Gemini 3.5 Flash-Lite remains provisional. No later milestone is authorized.

## Reproduce

Use the README's PostgreSQL, test schema, Firebase Emulator and browser prerequisites. Run database benchmarks separately from pytest. Hosted A and B cover subsets only. Stage C stays disabled.

```sh
cd backend
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy app tests
APP_ENV=test DB_TARGET=test uv run --frozen alembic check
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 uv run --frozen pytest -q
uv audit --locked
cd ../frontend
npm run format:check && npm run lint && npm run typecheck && npm test && npm run build
PLAYWRIGHT_HTML_OPEN=never npm run test:e2e -- --repeat-each=2 --retries=0 --reporter=list,html
cd ..
python3 tools/audit.py
```

## Acceptance matrix

| Requirement | Evidence and disposition |
| --- | --- |
| Baseline, exception, existing schema | Verified before UI. PostgreSQL dev, test and E2E remain at 0008. Alembic check found no new operations. Migration regression retained. |
| Permissions and lifecycle | Strict schemas, exact consent, bounded workers, owner isolation, invalidation, cancellation and commit reconciliation passed automated tests. Six starts per minute apply to assisted work. Manual generation shares worker limits and keeps prior workflow semantics. |
| State and correctness | Table deltas, independent validation, two siblings, no-option case, locked work, partial work, unknown estimates, historical scheduling, risk and recovery tests passed. No unauthorized activation or progress changes observed. |
| Backend | 248 passed including 52 additional cases. Starlette warned about its deprecated httpx TestClient integration. No dependency change. |
| Frontend | 37 passed including seven additional tests. Production build, ESLint, Prettier and TypeScript passed. Ruff lint and format and mypy passed. |
| Browser and HTTP | All 53 journeys passed twice. No retries, skips, flakes, failures or runner errors. Total local test executions were 248 + 37 + 106 = 391, excluding benchmarks, focused reruns and hosted checks. |
| Local performance | Warm latency, status, contention and busy-response limits passed. Offline instrumentation limitation conditionally accepted. Successful 32 MiB end-to-end trace unverified. See segmented measurements above. |
| Security | Three prior and two temporary conditional findings, zero resolved. Reassessed at closure. Temporary approval ends at next phase review or earlier triggers, at latest 2027-01-30T04:24:10Z. 27 guard tests and 147 backend regression cases passed. |
| CI | Only hosted quality and database jobs enabled. Check the PR for current results. No hosted browser job. |
| Owner review and acceptance | Personal review accepted 22/22. Offline engineering accepted effective on merge of PR #14. Subsequent implementation requires new authorization. |

The browser suite tests revision and base changes before submission. Backend fault injection tests changes during calculation. The recovery and risk regressions supplement the narrow-screen check. That journey directly asserts a preserved lock, keyboard use, unknown work and partial acknowledgement. It does not separately assert every protected-time rule or the heuristic-gap wording. A duplicate HTTP submission exercises concurrency independently of the component's click guard.

## Browser and HTTP results

Mac Terminal Chromium run verified against the HTML report. Each cell is a pass with duration in milliseconds. One attempt each, zero retries, failures, skips, flakes or runner errors. Total runner time including deliberate rate-limit pauses was 749.5 seconds.

| File and line | Journey | Pass 1 | Pass 2 |
| --- | --- | ---: | ---: |
| academic.spec.ts 74 | term through confirmed partial progress and reload | 1551 | 1180 |
| academic.spec.ts 88 | correct, re-estimate, split and explicitly finish | 1590 | 1519 |
| academic.spec.ts 121 | isolated contexts, archive, restore and safe deletion | 1230 | 1132 |
| academic.spec.ts 154 | 360px keyboard editing, overnight sleep and dated exception | 435 | 379 |
| academic.spec.ts 213 | schedule, activate, reload and advance time without progress | 1293 | 1101 |
| academic.spec.ts 244 | reject a replacement and prevent stale activation | 1644 | 1490 |
| academic.spec.ts 274 | block empty capacity and require explicit partial approval | 1220 | 1103 |
| academic.spec.ts 295 | preserve a locked session and isolate another student | 1612 | 1447 |
| academic.spec.ts 406 | shared deficit across two assignments | 767 | 747 |
| academic.spec.ts 413 | deadline shortage with later spare time | 250 | 233 |
| academic.spec.ts 428 | missing effort requests review | 348 | 335 |
| academic.spec.ts 437 | fresh evidence after confirmed work | 468 | 458 |
| academic.spec.ts 470 | recovery · availability | 460 | 450 |
| academic.spec.ts 470 | recovery · deadline | 526 | 461 |
| academic.spec.ts 470 | recovery · lock | 294 | 283 |
| academic.spec.ts 470 | recovery · missed | 1096 | 1165 |
| academic.spec.ts 470 | recovery · mobile | 599 | 454 |
| academic.spec.ts 470 | recovery · prerequisites | 503 | 525 |
| academic.spec.ts 470 | recovery · stale | 655 | 711 |
| academic.spec.ts 470 | recovery · unknown | 568 | 507 |
| academic.spec.ts 653 | paste with keyboard at 360px and approve one record | 1246 | 1452 |
| academic.spec.ts 670 | brief shows duration as reference and PDF stays disabled | 878 | 857 |
| academic.spec.ts 682 | reject oversized and encoded proxy uploads | 52 | 45 |
| academic.spec.ts 699 | ambiguous dates require correction | 973 | 986 |
| academic.spec.ts 714 | conflicting revision retains existing deadline | 922 | 1033 |
| academic.spec.ts 722 | decomposition requires revised balance | 918 | 914 |
| academic.spec.ts 734 | stale selection cannot commit | 1108 | 1195 |
| academic.spec.ts 745 | manual entry survives unavailable analysis | 1000 | 1006 |
| academic.spec.ts 757 | equivalent afternoon deadline stays unselected and discard is read-only | 994 | 1015 |
| academic.spec.ts 781 | academic records, upcoming deadline and workload | 551 | 371 |
| academic.spec.ts 795 | unknown estimates remain uncertain | 340 | 317 |
| academic.spec.ts 805 | missed session preserves work and invalidates fit | 326 | 344 |
| academic.spec.ts 853 | unsupported tools, identity overrides and stale revisions | 172 | 170 |
| academic.spec.ts 868 | repeated and cancelled calls preserve workspace | 214 | 212 |
| academic.spec.ts 880 | foreign record denied | 303 | 278 |
| academic.spec.ts 993 | schedule draft preserves academic state | 866 | 545 |
| academic.spec.ts 1002 | January 11 missed session retains 90 minutes | 481 | 489 |
| academic.spec.ts 1015 | student applies one alternative and closes its sibling | 647 | 614 |
| academic.spec.ts 1051 | recover after reload and reject without replacement | 650 | 687 |
| academic.spec.ts 1069 | missing intent and model approval denied | 319 | 264 |
| academic.spec.ts 1083 | foreign operation and unauthenticated status denied | 423 | 395 |
| academic.spec.ts 1112 | concurrent operations and replay leave one draft | 267 | 277 |
| academic.spec.ts 1130 | revision and active base invalidate scope | 291 | 291 |
| academic.spec.ts 1163 | expired proposal cannot activate | 288 | 258 |
| academic.spec.ts 1187 | cancel before submission leaves no draft | 335 | 406 |
| academic.spec.ts 1194 | lost response reconciled without retry | 1652 | 1707 |
| academic.spec.ts 1208 | locked session survives narrow keyboard review of partial draft | 499 | 562 |
| account.spec.ts 7 | same-origin proxy enforces session and CSRF boundaries | 28 | 33 |
| account.spec.ts 45 | protected account requires a session | 111 | 115 |
| account.spec.ts 66 | register, persist settings, sign out, sign in and permanently delete | 768 | 755 |
| connectivity.spec.ts 4 | renders the live API result and supports keyboard recheck | 243 | 177 |
| connectivity.spec.ts 50 | mobile failure, then retry against live FastAPI | 245 | 235 |
| connectivity.spec.ts 63 | local servers expose the expected public contract | 26 | 25 |
