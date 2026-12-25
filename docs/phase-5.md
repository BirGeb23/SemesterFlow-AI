# Phase 5 · Workload and deadline evidence

The Phase 4 baseline is d92e084 (merged PR #7). The analysis concerns the authenticated student's declared study windows over 1–14 local dates. No records are created. Six independent evidence codes distinguish overall shortage, deadline shortage, missing information, heuristic gap, undetermined feasibility and verified fit. Overdue work is a separate urgency reason.

## Proof contract

At each confirmed deadline in scope, sum known remaining minutes of unfinished whole assignments or active leaves exactly once, using the Phase 3 corrected progress baseline. Exclude unknown quantities, overdue and later work. Deduct only eligible future credit for the same task. This gives a lower bound D conditional on the student's estimates. Unknown work can increase the deficit.

Merge declared windows and remove the union of protections and mandatory blocks. Debit elapsed bookings and the full daily cost of mandatory bookings once against their date. Unlocked future sessions are replaceable. Count free time from the current minute, including its partial fraction as a whole minute. Clip each day to its remaining allowance, taking earliest minutes first. This maximizes every prefix. Relax session lengths, sequencing and extra breaks for free minutes. No proposal review buffer applies. The resulting U is an upper bound. A positive D − U proves at least that many missing minutes. Report the maximum, never the sum of overlapping deficits. Never attribute shared deficits to individual courses.

Apply this same test at the horizon end. A deadline can fail even if the whole period has enough minutes. Nonnegative margins and partial placements establish neither fit nor impossibility. Only a matching, independently validated complete plan can support a fit. Invalid assumptions suppress proof.

## Calendar and reservation assumptions

The ledger is conditional on declared availability, not a claim about undeclared time. Within the horizon, once at least one available interval intersects an assessed date, only declared windows count. Unlisted hours are closed. A fully blocked or elapsed set of windows gives explicit zero free minutes. No available rules, rules with no occurrence in range, unresolved local wall time and unsupported sub-minute records produce separate review states. The system cannot tell whether a student forgot another window. Overlapping declarations and protections count once. Original zones and actual elapsed UTC minutes apply across daylight saving changes.

The existing schedule repository supplies mandatory future locks, in-progress reservations and relevant history. A future unlocked block is replaceable. For example, 20 minutes into a 60-minute booking with 100 remaining after logged progress, reserve at most the 40 future minutes, leaving 60 to place. The full booking consumes daily allowance. No elapsed session creates a work log. At a fractional assessment minute the computation optimistically includes the current minute once, as free or reserved. Under the Phase 4 whole-minute contract, this relaxes the bound safely. Credits cannot exceed the task's remaining workload. Conflicting, overlapping, late, out-of-range or over-budget reservations suppress the proof. A fixed dependent whose prerequisites are not already covered by earlier fixed work also triggers conservative review. The result may withhold a proof where a feasible prerequisite arrangement exists.

Implementation uses the shared immutable snapshot and calendar union/subtraction, an earliest-first daily capacity prefix and binary searches at sorted deadlines. Thresholds apply to the smallest supported margin among groups with residual effort. Unknown or exhausted estimates contribute no invented minutes. A positive known deficit remains valid with additional unknown work. Overdue records use a separate reason with time relative to the server clock.

## Evidence and urgency

| Code | Interpretation |
| --- | --- |
| overall_shortage | Known in-range residual demand exceeds free capacity through the final local date. |
| deadline_shortage | A cumulative deadline group exceeds capacity by that cutoff. Later windows cannot erase it. |
| missing_information | Estimate, completion, prerequisite, deadline, coverage or booking review needed. |
| heuristic_gap | Matching saved placement left known work out or stranded below the minimum. Never a proof by itself. |
| undetermined | No supported complete-fit conclusion for some relevant work. |
| verified_fit | A matching, independently validated active plan covers the workload. |

A matching active plan requires owner scope, planning revision, dates, current engine and timezone provenance, snapshot and result digests, matching stored sessions and unchanged inputs. Check the original plan independently and reject fit once a session starts. A different horizon, changed lock or edited record cannot borrow the plan's proof. Preview proposals are excluded. Incomplete inputs or out-of-range work prevent Low.

Critical means overdue work or a proven shortage. High means a nonnegative margin below the shortest session. Moderate begins at that minimum and ends just below the preferred duration. Low requires at least the preferred margin and a verified fit. Equal minimum and preferred removes the Moderate band. Needs review indicates uncertainty separately from urgency. A placement gap alone cannot raise urgency. The margins are optimistic spare time, never probabilities. Reading with 24 spare minutes is High at minimum 25, laboratory work with 25 is Moderate, and examination prep with 50 needs verified coverage to qualify as Low. Two projects sharing six hours against eight hours of demand have a shared two-hour deficit.

## Read API and freshness

Authenticated GET /api/v1/risks?days=7 accepts only days from 1 through 14. Missing session returns 401, invalid scope 422, oversized snapshot 409. Cache-Control is no-store. No migration, cached analysis table, external provider calls for calculations or mutation endpoints. Assessment reads the authenticated workspace under the existing owner transaction. It returns saved record IDs, never student credentials or email.

The response includes assessed_at, next_assessment (next UTC minute), timezone, inclusive start_date and end_date, revision, active_version, plan_status, scope, assumptions, coverage, aggregate minutes, evidence, reasons, urgency, records and deadlines. Each deadline includes elapsed or remaining minutes relative to assessment, cumulative known effort, fixed credit, residual demand, free capacity, margin, minimum shortage and urgency. Null capacity means the proof is withheld. Example subset from the local API through a disposable synthetic account follows.

```json
{"days":2,"timezone":"UTC","in_range_known":480,"capacity":360,"minimum_shortage":120,"urgency":"critical","evidence":["deadline_shortage","overall_shortage"]}
```

Workspace summarizes all courses even if the course list is filtered. Schedule follows the chosen horizon and separates saved evidence from previews. Refetch on mount, data or horizon change, focus, visibility change and after schedule submissions. Recheck at the earlier of 30 seconds and the next server minute adjusted for request time. Hide prior values during refresh and on error. Ignore late responses from obsolete requests. Cross-tab edits can take up to one polling interval while visible. Browser suspension or unavailable services can delay updates. Reload on resume if necessary.

## Verification and measurement

From backend, run `uv run --frozen pytest -q tests/test_risk.py tests/test_risk_oracle.py` and `uv run --frozen python -m benchmarks.risks`. See [complete Mac instructions](local-development.md#verify). The independent test enumerates all 729 assignments of task A, B or idle to six minutes for each of 72 synthetic configurations. It enforces distinct deadlines, duration, rest, a blocker, daily limit and optional lock without calling production proof or placement helpers. Neither prefix exceeded the independently established minimum unmet demand. The separate Phase 4 sweep validates 85 constructed solutions, detects all 20 daily-limit deficits and replays 17 historical partial proposals without regenerating them. No false shortage was found in these fixtures.

| Tasks | Dates | Analysis median ms | Traced peak KiB | Authenticated API median ms |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 7 | 0.195 | 11.6 | 6.42 |
| 10 | 14 | 0.310 | 12.1 | 5.86 |
| 50 | 7 | 0.230 | 29.4 | 5.85 |
| 50 | 14 | 0.355 | 35.1 | 5.28 |
| 100 | 7 | 0.290 | 51.5 | 6.79 |
| 100 | 14 | 0.443 | 60.5 | 6.52 |

Local pure runs use fifteen repetitions, overlapping rules, dependencies and a locked session. All outputs matched. A separate tracemalloc pass measures allocations. API measurements are ten warm loopback requests per configuration to FastAPI, PostgreSQL and emulator authentication with a disposable account, independent 70-minute tasks and 09:00–17:00 daily windows. No witness or browser rendering in these timings. The measurements are neither load tests nor guarantees. Existing limits of 100 active tasks, 128 rules and 512 commitments or reservations apply. Historical workspace reads still precede limits.

## Review evidence · December 23, 2026

- Backend passed 105 tests, including PostgreSQL rollback and reapplication, no drift, authorization, owner isolation, no-write snapshots, corrected work and emulator deletion. One existing Starlette TestClient deprecation warning. Frontend passed 25 tests. Ruff, mypy, Prettier, ESLint, type checking and production build passed.
- The first completed Mac browser run had 35 passes. The first group attempted 31 authentication operations inside the 30-per-minute window and the account deletion assertion failed. The final suite spaces both groups and keeps the limiter and assertions intact. The fresh Mac HTML report recorded 36 passes in 243.65 seconds, zero skipped, flaky or retried results and no attachments.
- Twice each: connectivity and keyboard, mobile retry, public contract, CSRF, protected account, identity lifecycle, progress reload, corrections and splitting, archive and isolation, mobile overnight rules, activation with clock advance, rejection and staleness, partial approval, lock isolation, shared deficit, earlier deadline, missing estimate and fresh evidence after logging.
- Frontend audit clear. The existing three moderate CLI advisories remain within [the local-only accepted boundaries](phase-2-security.md). No affected paths in the inspected builds. Pattern scans covered the index, built JS and final browser report. Hosted A and B only. See the PR for published results.
- No new dependencies, schema changes, production configuration or automatic plan changes.

## Owner acceptance

The owner completed personal application review and formally approved the implementation at `1f49c2e36158b4b4a09f2343087f929dd16c9a64`. Phase 5 is complete effective on merge of [PR #8](https://github.com/BirGeb23/SemesterFlow-AI/pull/8) after both hosted checks pass. The retained suites total 166 successful executions (105 backend, 25 frontend and 18 browser/HTTP journeys twice). The 72 oracle configurations covered 52,488 candidate allocations. All 80 positive cumulative shortage labels were detected across 48 configurations, with no observed overstatement. Follow-up checks are excluded from the total.

The owner accepts dependence on declared estimates and availability, conservative withholding of unsupported proofs, existing heuristic and record limits, temporary review ports, and unmeasured production concurrency and real-student usability. A placement gap alone never proves a shortage. Feasibility can remain undetermined.

Another tab may display the last timestamped assessment until focus, visibility change or the next scheduled refresh (normally within 30 seconds, possibly longer under timer throttling). Immediate cross-tab invalidation is deferred. Recovery must revalidate current state before activation.

The three moderate Firebase CLI advisories remain conditionally accepted only under the [local security boundaries](phase-2-security.md). Keep CLI tooling separate, the emulator on loopback and hosted Stage C disabled. Use only synthetic records on a trusted isolated machine without production credentials.
