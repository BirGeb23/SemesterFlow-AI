# Phase 3 · Academic records and availability

[PR #6](https://github.com/BirGeb23/SemesterFlow-AI/pull/6) records Phase 3 completion upon merge into main following owner approval and verification. This record covers synthetic local development only. The [Mac instructions](local-development.md) include setup, verification and a [hands-on exercise](local-development.md#try-phase-3). Scheduling, recommendations, AI and deployment remain outside this phase.

## How a save works

1. Open Account, then Workspace. Next.js renders the protected pages from frontend/src/app/(academic). The proxy redirects visitors without a session. FastAPI verifies every session, including requests made without the UI.
2. In Courses, create a term, then a course inside it. Create Portfolio with an initial estimate of 180 minutes. The form holds its input in the page and sends JSON through the same-origin API. The server uses the session to find the student and checks the parent course. A different student's course ID cannot grant access.
3. Record 30 confirmed minutes. The database stores a log. Python subtracts 30 from 180 and returns 150 remaining. Correcting the log to 20 changes the result to 160. No stopwatch, clock advance or future reservation can create work.
4. The page reloads the student's snapshot after a save. Authentication, invalid input, stale edits and outages are handled separately. Correct and resubmit recoverable input in place. A stale version needs an explicit reload that discards the conflicting form. Unsaved edits have no durable storage.
5. GitHub runs fast checks and PostgreSQL tests on changes. The full emulator and Chromium tests run on the Mac. Each covers behavior the other cannot establish.

## Code map and storage

| Location | Responsibility |
| --- | --- |
| frontend/src/app/(academic), components/academic, lib/academic.ts | Workspace, courses, course detail, assignment detail, availability, reusable edit/retry controls and display formatting |
| backend/app/api/v1/{academic,steps,availability}.py | Session-scoped reads, validated commands and transitions |
| backend/app/schemas, repositories/academic.py | Strict input shape and owner-scoped queries and writes |
| backend/app/services/{workload,progress,overlap}.py | Pure remaining-time calculation, aggregation and interval warnings |
| backend/app/db/academic.py, backend/migrations/versions | SQLAlchemy Core tables using the shared metadata and four Alembic revisions |
| backend/tests, frontend/tests, frontend/e2e | Provider, persistence, UI and journey tests |
| .github/workflows/quality.yml, tools/audit.py | Two hosted jobs and lockfile audit gates |

The existing users.planning_revision starts in 0001. The authenticated request locks the owner row. An effective academic transaction advances it once, even for a batch. Mutable records have a positive revision, UUID, owner, creation timestamp, owner-scoped unique creation_key and immutable SHA-256 fingerprint of normalized request data. Work logs use creation_key as their submission key. Directed edges use their dependent step's revision. Composite foreign keys enforce matching owners and assignment membership. Account-level deletion cascades. Ordinary removal checks history before deletion.

| Revision | Tables and invariants |
| --- | --- |
| 0002 | academic_terms → courses → assignments. Inclusive ordered dates, overlapping terms, optional nonunique codes, nonblank titles, low/normal/high priority, positive nullable initial effort and mutually exclusive pending date or confirmed instant with zone. Owner/parent and owner/due/ID indexes. |
| 0003 | work_logs references the assignment. Positive actual_minutes, worked_at and a unique PostgreSQL identity sequence. Adds remaining_estimate_minutes, baseline_actual_minutes and baseline_sequence on assignments. Insertion order determines credit, including for backdated work. |
| 0004 | subtasks adds display_order and independent budgets. subtask_dependencies stores directed pairs with composite references and no self-links. Assignments gain whole/steps mode. Optional work_logs.subtask_id must match the owner and assignment. Order, prerequisite and leaf-log indexes. |
| 0005 | availability_rules preserves weekday (Monday 0), local times, overnight flag, IANA zone, effective dates and kind. commitments preserves ordered instants and zone. Indexes cover owner and weekday/effective date or start instant. |

## API reference

All paths below use /api/v1. Use the HttpOnly session, exact Origin and X-CSRF-Token from GET /auth/csrf for writes. Send a UUID Idempotency-Key for creates and weekly PUT. Reuse the same key and body on uncertain submission. A changed create payload with the same live key conflicts. PATCH, PUT and DELETE require the relevant revision. Stale replacements return 409 without applying changes. Creation keys live with the records, so permanent deletion also ends replay protection for those keys. HTTP 201 indicates creation, 200 a read or update, 204 removal, 401 invalid session, 403 invalid mutation proof, 404 missing or inaccessible resource, 409 conflicting state, 413 oversized body and 422 invalid input. Use only opaque resource IDs in page URLs.

| Methods and path | Behavior |
| --- | --- |
| GET /workspace | One owner snapshot including preferences, academic history, weekly rules, warnings and dated commitments |
| GET, POST /terms, /courses, /assignments | Title and dates, term_id and optional code, or course_id with optional priority, initial_estimate_minutes and deadline. List filters include term_id for courses and course_id, state, due_from and due_to for assignments. |
| GET, PATCH, DELETE /terms/{id}, /courses/{id}, /assignments/{id} | Edit details, archive or restore separately. Delete unused records with revision and confirmation equal to DELETE. Whole tasks accept completed and remaining_estimate_minutes. |
| GET, POST /assignments/{id}/work-logs | List or log positive actual_minutes with assignment revision, optional worked_at and matching subtask_id in steps mode. Server time is the default. |
| PATCH /work-logs/{id} | Correct effective minutes against the log revision. Preserve original submission identity. |
| GET, POST /assignments/{id}/subtasks | List or submit steps with title and optional initial_estimate_minutes, parent revision and confirmed. Require revise_balance for an unknown or changed initial split. |
| GET, PATCH, DELETE /subtasks/{id} | Read, edit title/order, revise, complete, reopen, archive, restore or remove unused steps. |
| PUT /subtasks/{id}/dependencies | Replace prerequisites as a UUID array. Reject self, duplicate, archived or foreign references and cycles before replacing edges. |
| GET, PUT /availability | Replace the whole rules array atomically using the returned planning revision. Keep existing IDs to edit, omit IDs for new rules and omit a row to remove it. Kinds are available, sleep, essential and break. |
| GET, POST /commitments and GET, PATCH, DELETE /commitments/{id} | Dated essential, break or unavailable interval. Supply start and end in one zone. Editing replaces both endpoints. Confirm deletion with DELETE. |

Deadline input uses day, optional clock, zone and optional fold (0 first, 1 second). Date alone stays pending. Reject spring-forward gaps and require a choice for repeated hours. Save the UTC instant plus original zone. Changing the display zone re-renders the same instant. Weekly wall times stay local. Crossing midnight requires explicit acknowledgment. A missing weekly window never implies free time. Overlap prompts flag same-zone weekly conflicts, dated intersections and mixed-zone review. They do not compute capacity.

## Workload and transitions

- A missing or exhausted open estimate contributes one unknown task. Always display known minutes alongside the count. Confirmed completion alone sets demand to zero.
- Re-estimation snapshots total actual and the latest insertion sequence. Remaining effort equals the revised budget less work after that boundary. Correcting earlier logs adjusts the baseline and history together. Correcting later logs changes the credited total. Completed tasks remain complete after a correction. Reopening a whole task or leaf requires a new positive budget.
- A confirmed split keeps prior parent logs. Actual totals include every effective log once. Only active leaf budgets supply remaining demand. Completing all active leaves prompts separate parent confirmation. Reopening the container restores review without reviving completed leaves. Reopen the parent before reopening any step.
- Archive excludes descendants from active totals without altering their own state. Restore ancestors first. Remove dependency links before archiving a step. Unfinished steps require explicit acknowledgment. Restore archived work before correcting it. Historical logs cannot be deleted individually.

## Acceptance matrix

The local baseline was clean at 1b2ba7158edf38b70caccd1e8bb8f149a152bcf1 after [PR #5](https://github.com/BirGeb23/SemesterFlow-AI/pull/5). All three databases began at 0001. Auth emulator on 9099, health and CSRF returned 200 and anonymous profile returned 401. Baseline checks passed 28 Pytest and 10 Vitest cases.

| Gate | Verified evidence |
| --- | --- |
| M0 · Security | [Reassessment](phase-2-security.md#phase-3-reassessment) found the same three development advisories. |
| M1 · FR-COURSE-01 | Overlapping terms, duplicate codes, saved deadline, reload, edit, owner filters, archive/restore, deletion guards. 31 backend and 12 frontend cases passed. |
| M2 · FR-WORK-02 | Concurrent duplicate 30-minute submissions produce one log, 180 → 150. Correction to 20 leaves 160. Replay after correction preserves 160. |
| M2 · FR-WORK-03 | 120 and 150 against 120 stay open and unknown. New budget 40 less 10 leaves 30. Both correction boundaries covered. |
| M2 · FR-WORK-05 | 75 against 120 followed by confirmation leaves zero. Correction preserves completion. Reopening requires an explicit estimate. M2 passed 36 backend and 13 frontend cases. |
| M3 · FR-WORK-01 | 60 + 90 less 30 leaves 120. Replay, concurrent edits, invalid links and atomic rejection of cycles verified. |
| M3 · FR-WORK-04 | 120 actual against 300 followed by confirmed 60 + 120 split retains 120 actual and 180 remaining. Rejected split leaves no partial rows. Archive acknowledgment and parent-first reopening verified. M3 passed 39 backend and 13 frontend cases. |
| M4 · FR-TIME-01 | Sunday 23:00–07:00 survives reload. Monday overlap, breaks, essential time, unavailable periods, missing availability, invalid zone, DST and date-only prompts verified. M4 passed 41 backend and 13 frontend cases. |
| M5 · Identity and privacy | Real loopback emulator, PostgreSQL persistence, session expiry, CSRF, exact Origin, two users, preference retention, timezone edits and interrupted deletion. Eight populated tables checked before recovery and empty for the deleted owner afterward. |
| M5 · Migrations and transactions | Empty schema to head and back, seeded 0001 through each upgrade, downgrade and reapply in a rolled-back disposable schema. Composite ownership violation rejected. Injected failure rolled back. Development upgraded forward only. Before/after SHA-256 comparison of ordered account and preference rows matched. Alembic reported no drift. |
| M5 · Quality | 43 Pytest and 14 Vitest passes including earlier coverage. Ruff check and format, mypy, ESLint, Prettier, TypeScript and production build passed. FastAPI TestClient warns about future httpx integration changes. No dependency change made. |

## Browser evidence

The sandbox allowed four HTTP executions and denied 16 Chromium launches at Mach port registration. The first permitted Mac run had 14 passes and six ambiguous summary selectors. Exact known and unknown counts distinguish the summary from the split preview. The corrected Mac HTML report dated December 22, 2026 at 19:40:57 showed 20 passes in 16.63 seconds, one result per execution, no failures, retries, flaky cases or skips. A later invocation looked for Chromium in the default cache and failed before 16 browser launches. The final refresh used the project installation from a permitted Mac Terminal with PostgreSQL and the loopback Auth emulator running. From the checkout root, run the following commands.

```sh
export PATH="$PWD/.tools/node/bin:$PATH" PLAYWRIGHT_BROWSERS_PATH="$PWD/.tools/browsers" UV_CACHE_DIR="$PWD/.tools/uv-cache"
cd frontend
PLAYWRIGHT_HTML_OPEN=never npm run test:e2e -- --repeat-each=2 --retries=0 --reporter=list,html
```

The refreshed report on December 22 at 22:49 local time recorded **20/20 passes in 18.23 seconds**. Each scenario below had exactly two executions with one attempt each, zero skips and zero flaky outcomes. The report contained no attachments. Credential and non-fixture email scans returned no matches. Raw artifacts stay local.

Final checks on the application at f61f117 repeated all 43 backend tests, 14 frontend tests, lint, formatting, type checks and the schema drift check. The locked audits again showed zero frontend findings and seven moderate local-tool entries from the same three advisories. No compatible in-range fix was available. The existing temporary conditions remain in force.

| Local scenario | Passed |
| --- | --- |
| Live health result and keyboard recheck | 2/2 |
| Mobile failure and live retry | 2/2 |
| Public HTTP contract and CORS | 2/2 |
| Same-origin session and CSRF contract | 2/2 |
| Anonymous and invalid session redirects | 2/2 |
| Register, persist preferences, sign out, return and delete | 2/2 |
| Term through partial work and reload | 2/2 |
| Correction, re-estimation, split and explicit completion | 2/2 |
| Two contexts, archive, restore and safe removal | 2/2 |
| 360 px keyboard navigation, overnight editing and exception | 2/2 |

## CI and limits

Stage A runs 21 provider-independent backend tests, locked quality checks, both lockfile audits, frontend tests and a build. Stage B runs 16 database tests with a synthetic principal, an isolated PostgreSQL 17 peer socket, migrations and drift checks. The six remaining backend cases run locally. Hosted runners never install or execute Firebase CLI, the emulator or Chromium. GitHub permissions are read-only, action SHAs pinned, checkout credentials discarded, superseded runs canceled and no diagnostic artifacts uploaded.

The first five [Actions runs](https://github.com/BirGeb23/SemesterFlow-AI/actions/workflows/quality.yml) took 47 seconds (A passed), 53 seconds (database startup failed), 43 seconds (Ubuntu package missing), 33 seconds (superseded) and 71 seconds (both passed using signed PostgreSQL packages). Subsequent passes took 57, 64 and [49 seconds](https://github.com/BirGeb23/SemesterFlow-AI/actions/runs/51210888885). Hosted checks complement the local suite.

Limits include a single-owner in-memory snapshot, 8 KiB write bodies, small manual batches, coarse mixed-zone conflict prompts and no exhaustive assistive-technology audit. The 360 px check covers the availability journey. The emulator is restricted to trusted synthetic testing. No automatic scheduling, capacity totals, production rollout or student outcomes are claimed.
