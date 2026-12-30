# Phase 8A · Offline read-only tools

Owner-approved exception to Phase 7 sequencing for five offline reads only. Estimate 3–5 engineering days including integration and regression work. Reuse Phase 3 workspace and progress, Phase 4 calendar and Phase 5 risk snapshot under the existing principal lock. Add one strict mock function-call boundary and a compact synthetic demonstration. No migrations, new dependencies, provider transport or model authority. Test isolation, validation, stale reads, failure and unchanged data, benchmark each projection and run both browser passes. Final Phase 8 acceptance requires completion of Phase 7 including deferred 7B and pending 7C.

## Contract and scope

The Workspace panel asks a fixed missed-session question using a scripted Gemini-style sequence. This is a local simulator. It sends no free text to any provider. The mock request adapter accepts only typed function calls. No model makes calculations or approves anything. Phase 7's syllabus simulator and disabled live adapter are unchanged.

POST `/api/v1/agent/mock` requires the emulator configuration, same-origin session, Origin and CSRF header. POST keeps arguments out of URLs. Example request follows.

```json
{
  "days": 7,
  "calls": [
    {"id":"records","name":"get_academic_records","args":{"kind":"assignment","limit":5}},
    {"id":"due","name":"get_upcoming_deadlines","args":{}},
    {"id":"time","name":"get_available_time","args":{}},
    {"id":"work","name":"get_remaining_workload","args":{}},
    {"id":"risk","name":"get_deadline_risks","args":{}}
  ]
}
```

The typed report contains one revision, server time, zone, horizon end, day count, open-coursework scope and ordered answers with call ID, name and result. Supply the previous integer `revision` for freshness checks. The panel always supplies the workspace revision. Page and record filters restrict their own lists only. All aggregate numbers still describe the owner's complete open coursework within the stated analysis scope.

| Tool | Arguments and result |
| --- | --- |
| get_academic_records | Combines proposed course and assignment reads. Optional lowercase UUID course_id and assignment_id must match the same accessible hierarchy. Optional kind is course, assignment or subtask. Only IDs, parent IDs, kinds and titles. Sorted by kind then UUID. Excludes archived ancestors and completed work. |
| get_upcoming_deadlines | Open assignments with confirmed instants through midnight immediately after the last local day, inclusive. At or before as_of is overdue. Later than as_of through that boundary is upcoming. Missing or date-only items are unresolved. Original zone and pending date are preserved. Ordered by instant then ID with unresolved last. |
| get_available_time | Reports declared minutes from the current minute, longest single open session after minimum length, lead time, locks, breaks, daily cap and protections, required break, coverage and Phase 5 optimistic capacity upper bound. Never sum these values. The longest slot does not promise task placement. Unverified capacity returns null. |
| get_remaining_workload | Known minutes across all open work including beyond-horizon work and separate unknown count. Phase 3 effective logs and Phase 4 actionable leaves feed the Phase 5 assessment. Elapsed sessions never establish progress. |
| get_deadline_risks | Phase 5 urgency, plan status, evidence, reasons, overall and deadline shortage lower bounds. Missing information, undetermined feasibility and heuristic gaps remain distinct from capacity or deadline proofs and verified fit. No grade or probability. |

The last three tools require empty args. The first two accept offset 0–10,000 and limit 1–20 (defaults 0 and 10), with total and next_offset. A null next offset means end of list. Request smaller pages if encoded results exceed the response cap. Refresh on revision change. Separate requests are separate clock snapshots.

## Boundaries and failure handling

- One to five distinct calls with ASCII letter-led identifiers of 1–32 letters, digits, hyphens or underscores. Reject repeated tools and IDs within a sequence, unsupported fields, invalid types and query parameters. No automatic retries. A second HTTP request is a new authenticated read.
- One to fourteen local calendar days including today. The shared snapshot retains Phase 4 limits including 100 actionable tasks, 128 rules, 512 commitments and 512 reservations. Input cap 4 KiB within the existing 8 KiB request limit. Serialized answer cap 16 KiB and report cap 32 KiB. No partial success.
- Two concurrent sequences per process. Five seconds from admission, PostgreSQL statement timeout 1.5 seconds, one second per projection after shared snapshot construction. Deadlines are cooperative. In-flight synchronous work can finish before timeout rejection. Explicit cancelled=true aborts before analysis. Check client disconnect between projections and before release.
- The session principal locks the owner. Only that owner's workspace is passed into existing risk analysis. The fixed registry sees no database handle. Recheck the owner revision, active plan and session before release. Authentication may update last-seen or revocation state. No persistent conversation, raw document, model authority, proposal action, write tool, arbitrary URL or command. Titles are untrusted text rendered by React. Never send the workspace to a model.
- Redacted HTTP detail errors distinguish session rejection (401), CSRF failure (403), unavailable reference (404), conflict, cancellation or invalid result (409), size or validation (413/422), concurrency (429), unavailable dependency (503) and timeout (504). No raw payload in responses to validation errors.

## Personal review

1. Open [local registration](http://localhost:3000/register). Use a unique invented address such as phase8-review-42@example.test and a disposable password of at least 12 characters. Set UTC, daily limit 240, shortest 25, preferred 50, longest 90 and break 10 minutes. Use a fresh workspace.
2. Use tomorrow in UTC. For example, if today is December 30, 2026 UTC, tomorrow is Thursday December 31, 2026. For later reviews shift the dates and weekday together. Under Courses add a term called Studio from today through 30 days after today, a Design course, and Laboratory with a 90-minute initial estimate due tomorrow at 10:00 UTC.
3. Under Availability add one available interval on tomorrow's weekday from 09:00 to 15:00 UTC, effective tomorrow. No other windows, work, locks or progress. Return to Workspace. Under Offline tools choose **Run read-only check**.
4. Expect two records, Laboratory upcoming, 90 known minutes, zero unknown, 360 declared minutes, 240 optimistic minutes, 90 as the longest session and at least 30 minutes short by the deadline. Only 60 minutes precede the deadline. The question is a script. It does not create a missed session.
5. Add an assignment called Notes with blank estimate and date. Reload Workspace and rerun. Expect one unknown, Notes unresolved, and the known shortage retained. No verified fit. Repeating the check must not change progress or the schedule. Delete only your disposable test account when finished.

## Local measurements

Apple silicon MacBook Air, macOS 27.0.1 arm64, Python 3.13.5, FastAPI TestClient, local PostgreSQL 17 and loopback Auth. Use the [local environment](local-development.md) with the emulator running. From backend run the following.

```sh
APP_ENV=test DB_TARGET=test AUTH_MODE=emulator FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 uv run --frozen python -m benchmarks.agent
```

One synthetic course, ten one-hour assignments, one six-hour availability window and seven calendar days. Each row includes shared snapshot and authentication costs. First call per shape, 20 subsequent serial calls with nearest-rank p95, then one separately traced Python allocation sample. Byte-identical responses at fixed time. Browser verification was running concurrently. No dedicated production load or model timing.

| Request | First ms | Median ms | p95 ms | Peak KiB | Bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Records | 11.99 | 8.07 | 9.24 | 167.0 | 1575 |
| Deadlines | 7.77 | 7.68 | 8.21 | 173.7 | 1749 |
| Available time | 31.05 | 7.50 | 8.11 | 162.3 | 318 |
| Workload | 7.56 | 7.65 | 9.66 | 160.7 | 250 |
| Risk | 7.58 | 7.52 | 7.98 | 139.5 | 367 |
| All five | 9.02 | 8.57 | 8.94 | 215.0 | 3607 |

Regression benchmarks across 10, 50 and 100 tasks over 7 and 14 days recorded maximum configuration medians of 23.44 ms scheduling, 0.459 ms risk and 48.143 ms recovery. The 30-run Phase 7 text preview and ten-record confirmation p95 times were 29.33 and 50.33 ms. The earlier contention miss remains recorded.

## Acceptance and open gates

| Check | Evidence |
| --- | --- |
| Authorization and snapshot | Session absence, idle expiry, absolute expiry and revocation tested. Owner filters, foreign and mixed IDs, archived parents, clock boundaries and stale revision rejection covered. |
| Read-only integrity | PostgreSQL table comparison including work logs, proposals, active sessions, events and revision across success, repeat, rejection, cancellation, invalid results, stale inputs and timeout. Auth bookkeeping excluded. |
| Bounded behavior | Saturation, duplicate calls, disconnect, timing, strict arguments, oversized output and invalid negative minutes tested. Existing guard checks unchanged. |
| Local regression | 196 backend passes including 28 focused tool cases and extended identity tests. 30 frontend passes. Schema 0008, Alembic check, lint, formatting, types and production build passed. Existing TestClient deprecation warning remains. |
| Security | [Firebase decision](phase-2-security.md#phase-8a-reassessment) unchanged. No external model traffic or spend. Hosted C disabled. |
| Personal review and merge | All three scenarios passed. Owner accepted offline scope, effective on merge of [PR #13](https://github.com/BirGeb23/SemesterFlow-AI/pull/13). |

Phase 7B remains deferred and 7C pending. Keep PDF containment and ingestion, independent human labels, unseen evaluation, developer and audience eligibility, data handling, actual extraction and decomposition quality, separate budget and final integration acceptance open. Gemini 3.5 Flash-Lite remains provisional. No paid requests authorized. Final Phase 8 and all later work remain gated.

## Owner acceptance

The owner confirmed all three personal checks and accepted the five read-only tools, session controls, typed mock calls, snapshot checks, limits, state preservation, demonstration and evidence within offline scope.

| Scenario | Owner-confirmed result |
| --- | --- |
| A · Deadline shortage | Passed. The 90-minute assignment had 60 minutes before its deadline and a 30-minute shortage. |
| B · Missing information | Passed. The unresolved deadline and unknown estimate remained visible alongside the known shortage. |
| C · Read-only integrity | Passed. Repeated checks preserved records, progress and schedule state. |

308 successful executions. The [reviewed implementation](https://github.com/BirGeb23/SemesterFlow-AI/commit/c3300215b3c69a007090bab90ffabd3ab86d3a89) passed [hosted A and B](https://github.com/BirGeb23/SemesterFlow-AI/actions/runs/52666484515). At closure 196 backend tests including PostgreSQL and emulator integration and 30 frontend tests passed again. Build, lint, formatting, type checks and Alembic consistency at 0008 passed. The saved Mac report was rechecked for 82 successful executions across 41 journeys including all 35 historical journeys, exactly two passes each with no retries, failures, skips, flakes or runner errors. Retained browser evidence applies because the [tooling fix](phase-2-security.md#phase-8a-closure) changed no application code, production packages, browser tests or fixtures. See PR #13 for individual results. Hosted C remains disabled.

These limitations are accepted for offline development only. Scripted selection gives no evidence of actual Gemini reasoning. Cooperative timeouts may reject a result after synchronous work finishes. Measurements used a small synthetic dataset. Maximum-workload tool performance and production concurrency remain unmeasured. The [Phase 7 contention miss](phase-7-offline.md) and Starlette TestClient deprecation warning remain. No production or final agent acceptance.
