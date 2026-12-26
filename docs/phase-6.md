# Academic Recovery Mode · Phase 6 review

**Phase 6 complete effective on merge of [PR #9](https://github.com/BirGeb23/SemesterFlow-AI/pull/9).** The owner successfully tested the application and formally approved the reviewed implementation subject to final checks. Use the [Mac setup and verification instructions](local-development.md) with Node 24 and the repository's npm. Only synthetic records on a trusted development computer are supported.

## Try it yourself

1. Register a disposable account such as recovery-lab-01@example.test with a unique local test password. In Account save UTC and set daily limit 480, shortest session 25, preferred 60, longest 90 and required break 10 minutes.
2. From Workspace open Manage courses. Add a term spanning tomorrow through the next 30 days, then a Science course. Open Science, add Report with an initial estimate of 360 minutes and an explicit deadline tomorrow at 16:00 UTC.
3. In Availability create one available interval for tomorrow's weekday, effective tomorrow, 09:00–16:00 UTC. Leave the rest empty. In Schedule choose 2 days including today, generate a preview, confirm all 360 minutes fit and activate it.
4. Open Report and log 120 confirmed minutes. Return to Availability. Edit the available interval to 09:00–10:30 and add another from 10:40–12:10, same weekday, timezone and effective date. These are genuine saved changes. Keep the 16:00 deadline.
5. Open Schedule → Review recovery. Choose Several changes, 2 days, then Compare recovery options. Expect 120 logged, 240 known due, 180 available and a minimum shortage of 60. Protect deadlines can place two 90-minute blocks with the required 10-minute rest. There may be one option after deduplication. Expand both existing and proposed sessions. Check the outstanding minutes and absence of assumed extensions.
6. Choose Reject options and keep current plan. Reload. The prior version remains active with saved progress and reduced availability intact. Regenerate, acknowledge unresolved work for the 180-minute placement and explicitly approve. Reload to check Recovery active, version identity, both blocks and the unchanged 120-minute work log.
7. For a stale review, open a comparison, then log another 10 minutes on Report in a second tab. A stale warning or a rejected apply must prevent replacement. Reload and regenerate to see 230 remaining. Review does not alter actual progress.
8. On a separate synthetic account, lock a future session and add an unavailable interval over it. Recovery must request resolution without moving the lock. Unlock deliberately or correct availability. To check an out-of-range replacement, select only today while tomorrow still has sessions. The affected blocks are listed without an approval option.
9. Delete synthetic accounts through Account with reauthentication. Do not reset PostgreSQL or the emulator to clear records. Use a new validated preview to replace any accepted schedule later.

## Student workflow and algorithms

Recovery starts with an active version, including a stale one. Without one, use the ordinary schedule generator. Workspace links to Schedule on a warning. Confirm facts through existing academic editors first. Elapsed time establishes neither a missed session nor progress. Reason categories are student declarations and never edit estimates, work logs, locks, availability or deadlines.

The authenticated owner lock protects snapshot capture. The planner uses the same saved facts, time, timezone, horizon and Phase 5 evidence for both strategies. It releases the transaction during bounded generation and checks owner revision and active version before storage. A stale baseline's sessions are historical comparisons only. Future sessions outside the horizon block replacement. Incompatible reservations require correction.

- **Preserve routine** prefers legal old unlocked intervals among eligible tasks. Old times do not become locks. **Protect deadlines** propagates dependent due times in reverse topological order and prioritizes effective deadlines. Both use the existing bounded repairs, daily limits, sleep and break protections. Every option must pass the independent Phase 4 validator. Identical allocations collapse to one.
- Known in-range demand equals eligible remaining fixed credit plus discretionary placement plus unplaced effort, task by task. Elapsed minutes of a running block receive no remaining credit. Only saved work logs reduce demand. Parent and step effort are never summed together. Show overdue, uncertain, exhausted and later work separately.
- Compare cumulative unplaced minutes in ascending deadline order, total in-range gap, unchanged session count, same-task time overlap, displaced minutes and strategy key. Intersect same-task intervals before pairing displaced minutes. Remaining unmatched minutes are additions or removals. Earlier coverage can cost more total outstanding work. The recommendation states that trade-off and is withheld for uncertain comparisons.
- The mathematical lower bound stays common to both options. Never sum overlapping prefix shortages. If a bound exceeds a corresponding validated gap, stop. A placement gap beyond the proof is unresolved. A missing estimate prevents a complete conclusion. A proposal is never evidence of actual progress or an approved extension.

## API and storage

All paths use /api/v1, owner sessions and no-store responses. Send exact Origin, CSRF and a fresh Idempotency-Key for each mutation. Reuse a key only for an identical retry. Request fields outside the schema are rejected.

| Method and path | Contract |
| --- | --- |
| POST /recovery/preview | Supply base_id, revision, days (1–14) and reason (missed, availability, effort, deadline or multiple). Returns 201 with id, digest, summary, options, expires_at and stale. |
| GET /recovery/{id} | Return owner-scoped comparison, status and receipt. Immutable evidence remains available after accepted option supersession. |
| POST /recovery/{id}/apply | Send group digest, option_id and acknowledge_partial when outstanding work remains. Returns 200 with decision, selected version, event ID and decision time. |
| POST /recovery/{id}/reject | Send group digest. Returns a rejected receipt with no selected version. |

Illustrative response excerpt for the Report exercise, with identifiers and session details omitted:

```json
{
  "summary": {"actual": 120, "in_range_known": 240, "capacity": 180, "minimum_shortage": 60},
  "options": [{"strategy": "deadlines", "fixed": 0, "placed": 180, "gap": 60, "prefixes": [60], "partial": true}]
}
```

401 requires authentication, 403 requires a valid origin and CSRF, 404 conceals foreign records, 409 requires conflict resolution or regeneration, 422 rejects invalid fields and 429 signals occupied scheduling capacity. Clients cannot submit blocks or proof quantities.

Migration 0007 adds recovery_events and nullable event_id and strategy fields on schedule_versions. Same-owner composite references are deferred to permit group creation and erasure. Request keys and decisions are owner-scoped. One option per strategy, one active version per owner. The event retains the comparison, original session times, opaque academic IDs, reason codes, numerical consequences and decision receipt. No titles or free-text explanations. Ordinary activation and rejection reject grouped options. A single transaction rechecks the exact digest, base, revision, current records, planning engine, timezone, actual sessions, reservations, deadline evidence and consequences. Approval supersedes the prior version and closes sibling drafts. Replays return the original receipt. Rollback preserves the prior plan.

Draft lifetime is at most 30 minutes, bounded by midnight, upcoming starts and the next running-credit minute. Clock movement alone need not invalidate unchanged consequences. Focus and periodic refresh supplement the authoritative server recheck. Rejected and expired groups follow seven-day cleanup. Accepted evidence follows schedule history through owner erasure. Downgrade removes pending recovery drafts before dropping their association, to avoid exposing them to generic decisions. Never test rollback on the development database.

## Verification record

- 119 backend and 27 frontend tests passed. Includes PostgreSQL migration, rollback, reapplication, emulator integration, owner boundaries, erasure, concurrent decisions, failure rollback, stale inputs, forged payloads and bypass rejection. Ruff, mypy, ESLint, Prettier, TypeScript and production build passed. Existing Starlette test-client deprecation warning.
- New independent search over 72 six-minute configurations enumerates 729 assignments each with a required predecessor, daily cap, protected minute and optional reservation. No overstated minimum or invalid returned occupancy observed. All 85 known feasible fixtures had a complete option. All 20 daily-limit deficits and 17 historical gaps were replayed. Separate fixtures cover split/merge movement and the real deadline trade-off of 35 versus 30 total minutes unplaced.
- Final synchronized verification used the clean checkout at `fd275bfc43a375d756a55e9f2fbbc7be4a5b2221`. A fresh Mac Terminal run began on 2026-12-25 at 23:31:10 EST after the sandbox denied Chromium Mach port registration. Both ports were initially free. Playwright disabled server reuse. The new Next.js build on 3100 routed to FastAPI on 8100, with both processes rooted in this checkout and the isolated e2e database at 0007. Both stopped after the run.
- The new HTML report supersedes the earlier pre-refinement result. All 26 distinct journeys passed twice in 342.44 seconds, one attempt each, zero failures, retries, skips, flakes or attachments. Recovery coverage includes missed work, lost time, changed deadlines, prerequisites, conflicting locks, unknown effort, stale approval and mobile review. The 119 backend and 27 frontend tests also passed again. Hosted Stage C remains disabled.
- Final pure benchmark medians in table order were 6.655, 14.687, 11.510, 34.707, 17.400 and 48.280 ms. Maximum traced peak was 1529.5 KiB. All 15 repetitions per row matched. The API and apply results below are retained from the unchanged implementation.
- The owner accepted reliance on confirmed inputs, bounded heuristics, conservative evidence, identical alternatives, deferred immediate cross-tab invalidation, existing record and scheduling caps and unmeasured production concurrency and real-student usability. Approval still requires current transactional revalidation.
- The frontend dependency audit returned zero. Project npm 11.21.3 reports seven moderate CLI package entries under the three [existing conditional advisories](phase-2-security.md). System npm 11.11.0 also reports the existing exegesis-express parent via exegesis, which fails the strict package allowlist with that npm. No fourth advisory, lockfile change or production path was found. Use the documented project runtime. No allowlist expansion.

### Local performance

Run `uv run --frozen python -m benchmarks.recovery` from backend. Pure timing includes both strategies, Phase 5 assessment, comparison and validation on overlapping windows, prerequisite chains, a lock and lost time. All 15 repetitions per row matched the warm-up. Peak allocation was traced separately. API timing used a second workload on loopback with emulator authentication, 70-minute independent assignments spread across tomorrow to the horizon, 09:00–17:00 UTC windows, loss of tomorrow's first two hours and one active plan per disposable owner. Medians exclude CSRF retrieval and use ten warm previews. Apply is one observation per configuration. The temporary accounts were erased.

| Tasks | Days | Pure median ms | Peak KiB | Preview median ms | Apply ms |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 7 | 6.649 | 444.0 | 24.70 | 17.22 |
| 10 | 14 | 14.448 | 1417.9 | 33.36 | 21.73 |
| 50 | 7 | 11.503 | 530.9 | 35.57 | 21.79 |
| 50 | 14 | 35.210 | 1487.5 | 57.51 | 24.11 |
| 100 | 7 | 17.499 | 577.2 | 49.19 | 26.71 |
| 100 | 14 | 48.192 | 1530.1 | 80.02 | 29.51 |

All six met the proposed 250 ms pure, 16 MiB peak and 750 ms preview targets. Local observations do not establish production throughput or global scheduling optimality. No real student data or external integration was used.
