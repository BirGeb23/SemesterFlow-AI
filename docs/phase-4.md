# Phase 4 · Deterministic scheduling

[PR #7](https://github.com/BirGeb23/SemesterFlow-AI/pull/7) records Phase 4 acceptance effective on merge after all checks pass. The owner successfully reviewed generation, partial plans, locks, approval, rejection, progress, staleness and persistence. See [Mac setup and commands](local-development.md), [manual exercise](local-development.md#try-phase-4) and [privacy rules](privacy.md). Synthetic local testing only.

## How to read a plan

A student has 120 minutes left on Portfolio. They are available 09:00–10:00 and 10:10–11:10 before an 11:10 deadline. The preview places two 60-minute blocks. The ten minutes between them satisfy the default break. If 180 minutes remain, the same two blocks leave 60 unplaced. Review that gap and explicitly acknowledge it before activating a partial plan. If an estimate is missing or exhausted the student sees an unknown task separately from numeric totals. No time is invented.

- **Snapshot** takes a consistent copy of the student's planning inputs. It includes IDs, effective workload, prerequisites, deadlines, timezone rules and preferences. It excludes titles and credentials.
- **Calendar** translates the student's weekly rules to real dates and removes protected time. A recurring overnight rule can affect the beginning of the next day.
- **Engine** proposes reservations. The **validator** separately checks actual calendar minutes and verifies that a useful opportunity was not omitted.
- **Database and API** keep a proposal separate from the current version. Only explicit activation replaces it. Reading an agenda, activating it or advancing time never adds work logs.
- **Frontend** shows current and proposed times, deadlines, protected intervals, known unplaced minutes, unknown tasks and correction links. Rejection preserves the current schedule. Refreshes on focus and every 30 seconds detect changed inputs.

A second solved example uses Monday, January 11, 2027 in UTC. Read for 60 minutes at 09:00, take a fixed break until 10:10 and write for 60 minutes by 11:10. An essential commitment lasts until 13:00. After ten minutes of qualifying rest, practice from 13:10 to 14:00. The fixture places all 170 minutes and stays below a 180-minute cap.

## Generation rules

The pure Python modules under backend/app/scheduling receive frozen dataclasses and an explicit UTC clock. The API derives the owner's snapshot from Phase 3 workload views. Entire assignments or active leaves supply effort, never both. Completed predecessors count as satisfied. All-finished leaves prompt separate parent review. Use all active terms. Exclude archived ancestors and completed work. Preserve effective corrections and re-estimation baselines.

Use 1–14 local dates including today, default seven. Start new sessions no earlier than the next whole minute at or after now plus ten minutes. Honor the saved 25/50/90 minute minimum/preference/maximum defaults, ten-minute rest and 240-minute daily default unless the student changes them.

1. Expand rules in their original IANA zones with inclusive effective start dates and end dates. Include overnight carry-in. Round-trip both folds through UTC. Repeated or missing wall times require correction. Keep confirmed instants fixed. Use half-open intervals, round permitted starts up and ends down, and round protected intervals out.
2. Union touching and overlapping availability, subtract the union of sleep, breaks, essential time and dated unavailability, then split at local midnight. Missing availability gives zero capacity. Study-free gaps can count as rest outside availability. Essential and unavailable time cannot qualify. Sleep and fixed breaks can.
3. Seed valid locked and in-progress blocks and account for elapsed history. All current-date booked minutes count against the cap. Only the portion from the current UTC minute onward counts toward outstanding demand. If 20 minutes are logged in a 60-minute session 20 minutes after its start, remaining demand falls by 20 and the carried reservation credits 40. Do not subtract the original 60 again. Past sessions never imply completion.
4. Reject a lock outside the horizon, conflicting with protection, over budget, attached to inactive work or inconsistent with prerequisites. Review locks or wait for an in-progress session to end. Never move or shorten the reservation. Unlocked future blocks may be replaced only on activation.
5. Use chronological placement. For tasks ready at the same earliest legal start, sort by least slack, earliest confirmed deadline, high/normal/low priority, assignment ID, then task ID. Slack is the sum of eligible free minutes capped per date through the deadline or horizon, less unreserved effort. It is an ordering heuristic. Hold dependents until the full unfinished prerequisite is placed. Their earliest start is at least its end.
6. Count each scanned eligible-window candidate before duration filtering. Use the largest valid duration for tight windows or when the task can finish, otherwise prefer the saved duration. Shorten a proposed block to leave a legal final block when possible, capped at 128 such repairs. Extend unlocked blocks into legal adjacent minutes, then repeat insertion if a prerequisite has been released. Never pad a short assignment. Repair is local to generation. There is no automatic rescheduling of a current plan.

```text
freeze and classify work under the owner lock
release the transaction and normalize windows
reserve valid locks and account for earlier study
repeat
    while any task has a direct insertion
        rank legal candidates and insert the best block
        debit its task and day exactly once
    extend eligible blocks without changing locks
    when placement stalls, try one improving adjacent exchange or consolidation and repeat
until no additional minutes are placed
reconcile known balances and label unresolved tasks
independently validate
relock owner, reject changed revision or base, persist draft
```

Known pending = reserved + newly placed + explicitly unplaced. Unknown effort remains null. Reasons include missing time, missing deadline, passed deadline, unknown effort, parent review, below minimum, unresolved prerequisite, missing availability, beyond horizon and algorithm did not place. Zero active tasks means no work. Pending tasks with no sessions are blocked. Both prevent activation. Partial proposals require separate acknowledgment. A heuristic gap or horizon cutoff makes no assertion of mathematical infeasibility.

## Adjacent exchange correction · greedy-2

In the 09:00–09:40 and 09:50–10:50 fixture both normal-priority tasks are due at 11:10. Lower slack puts A (60) first. Shortening its first session to 35 to leave a legal 25-minute tail cannot free enough room for B (40) plus that tail and a break in the last hour. Extension previously restored A to 40, leaving 20 below the minimum. Choosing a different first length alone cannot place both tasks. The corrected result places B for 40 first and A for 60 second. The same 100 minutes reconcile with zero outstanding.

Keep the ranking and existing duration repair. Once insertion and extension stall, scan consecutive unlocked pairs in chronological order, at most 128 eligible pair evaluations per generation, counted separately from the 128 tail adjustments. Both blocks must share a local date. Move the second block intact inside the first slot only if its prerequisites still finish in time. Move the first to the second start and extend it within its window, deadline, fixed-successor cutoff, daily budget, maximum length and qualifying rest before the next block. Accept only a positive minute gain with no reduction of any other task’s minutes. Some work can move later within its deadline. Restart exhaustive direct insertion and extension after each success. Pair checks count as candidates and accepted exchanges as repairs. The unchanged independent validator checks the final result. Existing greedy-1 versions remain stored and show as stale. Generate a new preview before approval.

The regression checks exact sessions and repeated and reversed inputs. In 24 small cases the test enumerates both whole-task orders for first windows of 25–50 minutes in five-minute steps and second windows 5–20 minutes longer in five-minute steps. All reached full allocation. Negative checks cover deadlines, dependencies, locks, caps and rest. A follow-up task tests insertion after exchange. This neighborhood excludes cross-day moves, nonadjacent exchanges and multi-block permutations. Further avoidable gaps are possible.

A wider exploratory sweep used unequal whole-task windows u < v from 25 through 65 in steps of five, u + 10 + v ≤ 130, with matching task sizes, the same deadline and caps of 90, 105 and 135. All 105 results conserved minutes and repeated identically with reversed tasks. Twenty had insufficient daily cap. For the other 85 the validator accepted the full shorter-first solution. The previous greedy-2 engine completed 68 and left 17 partial. For example with windows of 25 and 50 and cap 135, it splits the longer task across both windows and leaves the shorter task out. The exchange moves two different already allocated tasks. It cannot merge two blocks of one task to make room for a third, previously absent block. The full sweep is now an acceptance fixture.

A fresh synthetic API check through localhost:3000 placed B then A for tomorrow UTC, activated the proposal and read back identical sessions. The temporary account was erased through reauthentication.

### Historical fragmentation cases before consolidation

Reproduce the synthetic sweep from backend with `uv run --frozen pytest -q tests/test_schedule_engine.py -k exploratory_two_window_quality`. The test now requires all 85 feasible inputs to be fully allocated and validates a separate full solution for each.

| Windows in minutes | Daily caps with avoidable gaps | Misses | Minutes left per case |
| --- | --- | ---: | ---: |
| 25 then 50, 55, 60 or 65 | 90, 105, 135 | 12 | 25 |
| 30 then 60 | 90, 105, 135 | 3 | 30 |
| 30 then 65 | 105, 135 | 2 | 30 |

All six patterns have two independent tasks with the same deadline and two windows separated by ten minutes. Median gap 25 minutes, maximum 30. With default cap 240 and deadline 14:00 UTC, all six still missed work with either zero or five extra minutes in the second window. Ten extra minutes resolved all six. These targeted inputs cannot estimate population frequency. This prompted the final correction below.

## Final consolidation · greedy-3

The earlier exchange needed two different tasks already on the agenda. When a longer task filled two slots in fragments, the shorter task had no block to exchange. After direct insertion, extension and exchange stall, scan adjacent unlocked fragments of the same task on one local date. Keep the later start and extend its end by the earlier duration. Reject any conflict with the window, protected time, maximum length, qualifying rest, deadline or fixed successor. Only commit this move together with an eligible replacement inside the earlier slot. Rank replacements by available slot minutes minus outstanding effort, then deadline, priority and stable identifiers. Preserve every prior task total. Debit only the added minutes against the cap and restart ordinary placement. Existing locked or in-progress reservations never move. Previous engine versions remain stored and require fresh review.

The new pass shares a budget of 128 pair and replacement evaluations per generation, separate from the existing exchange and tail budgets. It leaves unmatched fragments alone. It does not search across days, nonadjacent blocks or arbitrary multi-task arrangements. A heuristic gap alone cannot establish infeasibility.

**Results.** Feasible completions rose from 68 to 85 of 85. All 17 former misses completed with one repair and eight total candidate evaluations each. A local ten-run batch of the 17 generation and validation calls took 2.19 ms median with a separate 36.64 KiB traced peak. All 20 restricted cases stayed partial within their caps. All 105 conserved minutes, repeated identically with input reversal and passed independent validation. Negative cases protect deadlines, dependencies, fixed blocks, protected time, duration limits, caps and rest. Both the 100-minute exchange and the 75-minute consolidation remain mandatory.

The live API on December 23 created two synthetic tasks due December 24 at 11:10 UTC. It placed B 09:00–09:25 and A 09:35–10:25, activated and retrieved identical sessions, then erased the disposable account. See the [short walkthrough](local-development.md#consolidating-two-fragments).

## Independent validation

validator.py shares typed inputs, boundary resolution and raw recurrence expansion with calendar.py. It never calls engine placement code, interval subtraction or its free-slot list. It builds its own permitted, forbidden, non-rest and occupied minute sets. It recomputes per-task and per-day debits from individual sessions, checks owner, IDs, task eligibility, sorted predecessor completion, durations, deadlines, exact locks, uninterrupted rest and all balances, and scans every possible minimum-length insertion and one-minute extension. It runs on generation and again on activation after checking current time, expiry, actual stored rows, revisions, unchanged reservations and both digests. Rejection fails closed. The occupancy check is independent of placement, while timezone conversion is a shared primitive covered by separate DST fixtures.

## Storage, transactions and API

Migration 0006 adds schedule_versions and study_sessions. A same-owner base reference, version and task foreign keys, matching leaf constraint, positive aligned intervals and a partial unique active-owner index protect storage. Application writes keep snapshots and allocation content immutable. A lock changes separate metadata and increments the planning revision. It can therefore mark the current version stale as well as older drafts. The current version stays visible. Affected future reservations need review. Retain history and archive referenced coursework.

A draft stores engine and timezone provenance, scope, clock, base version and planning revision, request identity, SHA-256 input and content digests, immutable allocation and task balances. Creation and decision keys are unique per owner within each operation family. Reusing a key with different content conflicts. Approval and supersession share one transaction serialized by the owner lock. A competing draft from the previous base cannot activate. Exact approval replay returns the original decision receipt even after supersession. An injected transaction failure preserves the prior plan. Retention and account erasure follow [privacy.md](privacy.md).

Use the session and /api/v1 prefix. The server verifies owner, CSRF and exact Origin. Keep request payloads out of logs and responses no-store. Use a UUID Idempotency-Key on POST. The client supplies no owner. Missing or foreign versions and blocks return 404. Stale edits, changed reservations, conflicting decisions or invalid constraints return 409. Bad shapes return 422. A busy generation pool returns 429.

| Endpoint | Contract |
| --- | --- |
| POST /schedules/generate | Optional days from 1 through 14. Returns 201 with the draft, digest, result, deadlines and sessions. |
| GET /schedules/current | Current version or null, with stale flag if applicable. |
| GET /schedules/{id} | Owner-only version, result, expiry and stale status. |
| POST /schedules/{id}/activate | Exact digest plus acknowledge_partial=true when required. Expires at the earlier of 30 minutes or first future block. Crossing into a new reservation or changing an in-progress minute requires regeneration. |
| POST /schedules/{id}/reject | Exact digest. Keeps current plan intact. |
| PATCH /study-sessions/{id} | Expected revision and locked boolean for a future current block only. |

## Measured performance

From backend run `uv run --frozen python -m benchmarks.schedule`. The fixture uses 10, 50 or 100 tasks with dependencies, overlapping weekly windows and a locked first session. Times are local medians of three repetitions after warm-up. Each output matched the baseline. Peak Python allocation is a separate tracemalloc pass including validation. Excludes database, HTTP and browser work.

| Tasks | Dates | Engine ms | Validator ms | Candidates | Peak KiB | Placed min | Unplaced min | Tail repairs |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 7 | 0.71 | 1.45 | 571 | 404 | 850 | 0 | 7 |
| 10 | 14 | 1.25 | 3.69 | 1257 | 1377 | 850 | 0 | 7 |
| 50 | 7 | 3.66 | 1.16 | 4522 | 454 | 1680 | 2470 | 25 |
| 50 | 14 | 12.73 | 2.50 | 17290 | 1395 | 3235 | 915 | 40 |
| 100 | 7 | 6.72 | 1.34 | 8911 | 465 | 1680 | 6570 | 15 |
| 100 | 14 | 21.28 | 2.71 | 34237 | 1402 | 3360 | 4890 | 50 |

Suggested local regression investigation thresholds for these fixtures are 100 ms combined median and 8 MiB traced peak. These are proposals, not service guarantees. Generation admits two concurrent calculations per API process. The snapshot limits active tasks to 100, rules to 128, dated events and retained reservations to 512 each. Generation checks the two-million-candidate and 512-block limits after insertion. The existing unpaginated workspace still reads all owner history before filtering. Highly fragmented calendars, heavy history and simultaneous load are outside these measurements. Larger cases need profiling before relaxing bounds.

### Correction benchmark comparison

Same command and fixtures. Baseline is the last pre-correction manual review run. Combined time sums the two component medians in milliseconds. Each of three repeated proposals matched its warm-up result. Placed and outstanding are minutes. Only the 50-task fortnight changed allocation, gaining 15 minutes. Peak traced allocation stayed below 1.4 MiB.

| Tasks / days | Prior combined | Engine | Validator | Combined | Candidates | Peak KiB | Placed | Outstanding | Repairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 / 7 | 2.17 | 0.72 | 1.46 | 2.18 | 571 | 404 | 850 | 0 | 7 |
| 10 / 14 | 4.81 | 1.28 | 3.82 | 5.10 | 1257 | 1376 | 850 | 0 | 7 |
| 50 / 7 | 4.95 | 3.87 | 1.23 | 5.10 | 4555 | 453 | 1680 | 2470 | 25 |
| 50 / 14 | 15.81 | 12.97 | 2.72 | 15.69 | 17317 | 1392 | 3250 | 900 | 41 |
| 100 / 7 | 7.87 | 6.80 | 1.36 | 8.16 | 8944 | 461 | 1680 | 6570 | 15 |
| 100 / 14 | 24.35 | 21.82 | 2.82 | 24.64 | 34305 | 1399 | 3360 | 4890 | 50 |

### Final benchmark verification

Same benchmark procedure. Prior combined times are the last pre-consolidation run. All repeated results matched. The allocation totals and repair counts remained unchanged across these six workloads. Peak traced memory stayed approximately 1.37 MiB.

| Tasks / days | Prior ms | Engine ms | Validator ms | Combined ms | Candidates | Peak KiB | Placed | Outstanding | Repairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 / 7 | 2.36 | 0.72 | 1.50 | 2.22 | 573 | 404 | 850 | 0 | 7 |
| 10 / 14 | 5.08 | 1.24 | 3.65 | 4.89 | 1259 | 1378 | 850 | 0 | 7 |
| 50 / 7 | 5.30 | 3.76 | 1.15 | 4.91 | 4555 | 453 | 1680 | 2470 | 25 |
| 50 / 14 | 16.10 | 13.20 | 2.62 | 15.82 | 17320 | 1393 | 3250 | 900 | 41 |
| 100 / 7 | 8.23 | 6.74 | 1.25 | 7.99 | 8944 | 461 | 1680 | 6570 | 15 |
| 100 / 14 | 24.92 | 21.91 | 2.78 | 24.69 | 34305 | 1398 | 3360 | 4890 | 50 |

## Local acceptance evidence · December 23, 2026

Baseline main d68c709 included merged PR #6. Revision 0005, both [baseline CI jobs](https://github.com/BirGeb23/SemesterFlow-AI/actions/runs/51241463778), 43 backend tests, 14 frontend tests and the prior 20 browser and HTTP results were checked before implementation. See [commands](local-development.md#verify) for reproduction. The PR checks provide the authoritative hosted results per commit.

| Area | Local result and evidence |
| --- | --- |
| Snapshot and time | Passed frozen clock, original zones, DST, overnight carry, protected intervals, daily limits and rest cases. |
| Placement and independent validation | Passed deterministic generation, enumerated small cases and negative mutations. Solved fixtures placed 100% on time. The constrained fixture placed 120/180. No unexplained minutes or hard violations in accepted fixtures. |
| Work, deadlines and locks | Passed carried reservations, corrections, changed inputs and inactive work cases. Time passing leaves progress unchanged. |
| Database | Passed blank installation, seeded migration, rollback and reapplication on disposable schema, drift check and upgrade to 0006. Development account and preference checksums matched before and after upgrade. |
| API and privacy | Passed owner boundaries, stale and competing activation, replay, atomic failure, retention and account erasure checks. |
| Student review | Passed mobile width, preview, explicit decisions, partial acknowledgment, persistence and account isolation. Keyboard and focus checks are targeted. Manual assistive technology testing remains open. |
| Regression and quality | 82 backend (75 previous and seven consolidation cases) and 17 frontend tests passed. Ruff, mypy, ESLint, Prettier, TypeScript and production build passed. |
| Security | Frontend audit clear. Seven moderate package entries remain tied to the same three [isolated CLI advisories](phase-2-security.md). No affected package paths in either Next build trace. Credential pattern scans of tracked files, static JS and the final report found no matches. No change to accepted local-only synthetic boundaries. |
| Performance | Six reproducible cases above. Full application load testing was outside scope. |
| Release | Hosted A and B only. Firebase Auth emulator and Chromium remain local. Owner review passed. Acceptance is effective upon verified merge of PR #7. |

### Local Playwright evidence

The Mac Terminal report at 16:09 local time recorded 28 expected in 89.98 seconds, zero unexpected, flaky or skipped, one attempt per result and no attachments. Each row passed twice.

| Phase | Scenario | Passes |
| --- | --- | --- |
| 1 | Live API and keyboard recheck | 2/2 |
| 1 | Mobile failure and live retry | 2/2 |
| 1 | Public HTTP contract | 2/2 |
| 2 | Session and CSRF proxy boundaries | 2/2 |
| 2 | Protected account | 2/2 |
| 2 | Register, persist, sign out, sign in and erase | 2/2 |
| 3 | Partial progress and reload | 2/2 |
| 3 | Correct, re-estimate, split and complete | 2/2 |
| 3 | Isolation, archive, restore and deletion | 2/2 |
| 3 | Keyboard, 360px, overnight sleep and exception | 2/2 |
| 4 | Generate, activate, reload and advance time | 2/2 |
| 4 | Reject and block stale activation | 2/2 |
| 4 | Block empty capacity and acknowledge partial plan | 2/2 |
| 4 | Preserve lock and isolate another account | 2/2 |

An earlier 20/28 run exposed a text locator issue and authentication throttling. The outstanding amount now has separate emphasis. The repeated academic group waits 61 seconds for the existing limiter. Only the isolated browser test factory overrides the scheduling clock. Authentication retains real time. Chromium required Mac Terminal because the execution sandbox denied browser startup.
