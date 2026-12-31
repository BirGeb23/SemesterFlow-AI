# SemesterFlow AI delivery plan

**Phase 0 complete** — The project owner approved the planning documents, merged in [PR #1](https://github.com/BirGeb23/SemesterFlow-AI/pull/1) on 2026-12-21. **Phase 1 complete** — The owner approved the foundation and [PR #3](https://github.com/BirGeb23/SemesterFlow-AI/pull/3) merged on 2026-12-21 (EST). **Phase 2 complete** — Effective with the merge of [PR #5](https://github.com/BirGeb23/SemesterFlow-AI/pull/5) into main. Review the [temporary Firebase CLI decision](docs/phase-2-security.md) at the start of every subsequent phase and on each documented trigger. Every phase requires separate approval. Routine Git and GitHub work within approved scope follows AGENTS.md. This roadmap alone authorizes no implementation, installations, service configuration or deployment.

[Project overview](README.md) · [Engineering rules](AGENTS.md) · [Architecture](docs/architecture.md) · [Acceptance requirements](docs/requirements.md)

## Delivery strategy

Build the manual academic workflow and deterministic engine first so Academic Recovery Mode can be tested independently of Gemini. Then add student-verified extraction, task decomposition and agent functions. The seven core capabilities reach feature completion at Phase 8. Phase 9 reserves an optional post-MVP integration. Phase 10 hardening can follow Phase 8 directly and is required before a release recommendation.

### Demonstrable milestones

| Phase | Demonstration |
| --- | --- |
| 1 | The local web interface displays the API health response. |
| 2 | A synthetic student signs in, saves preferences, returns and deletes the account. |
| 3 | A student saves coursework and records partial progress. |
| 4 | The first useful schedule survives activation and reload. |
| 5 | A student sees why competing deadlines exceed shared capacity. |
| 6 | Academic Recovery Mode restores a disrupted plan without Gemini. |
| 8 | All seven AI-assisted MVP workflows run together. |
| 10 | A release candidate passes the agreed readiness checks. |

Develop locally without mandatory paid services. Use local PostgreSQL, synthetic identities and scripted provider responses. Add Alembic migrations and persistence tests only when a feature needs its tables. Phase 2 introduces users, preferences and authentication sessions, Phase 3 records, constraints and logs, Phase 4 versions and sessions, Phase 6 recovery events, Phase 7 imports and proposals, and optional Phase 9 calendar tables. Migrate a clean database and upgrade the preceding schema with synthetic records preserved.

## Phase 0 — Planning

**Scope** — Only AGENTS.md, PLANS.md, README.md, docs/architecture.md and docs/requirements.md.

| Acceptance criterion | Verification |
| --- | --- |
| Architecture and component responsibilities defined | Inspect the module table, calculation boundaries, agent loop and approval flow. |
| MVP and deferred features explicit | Check all seven core capabilities, Academic Recovery Mode emphasis and deferred calendar, LMS and advanced personalization. |
| Database entities and relationships proposed | Review ownership, task dependencies, independent work logs, version history and optional provider links. |
| API conventions established | Check versioning, methods, identity, errors, validation, pagination, concurrency and retries. |
| Security and privacy documented | Review untrusted input, secret handling, isolation, minimal collection, protected time and explicit approvals. |
| Measurable phase gates and evaluation methods present | Verify every phase has automated checks and pass conditions. Check planning time, recovery time, extraction, feasibility, satisfaction and repeat use. |
| Documentation-only scope preserved | Inspect workspace contents against the starting inventory. No implementation, installations, service configuration, history rewrites or deployment. |

**Automated check** — Run read-only checks for exactly five new nonempty Markdown documents, valid relative links, unique requirement definitions, resolved roadmap references and all eleven phase headings. Manually review cross-document meaning. Pass with zero missing documents, broken links, missing references or discrepancies left unresolved.

## Phase 1 — Foundation

**Depends on** Phase 0 review and explicit approval. The checkout was reconciled with the existing MIT-licensed repository. Recheck branch and upstream guidance before scaffolding.

- [x] Establish frontend and backend tooling, typed API health response, separate local, test and production settings, ignored secret files, placeholder configuration and reproducible local setup instructions.
- [x] Run type checking, linting, formatting, Pytest health tests, Vitest rendering tests, the production build, Playwright HTTP checks and configuration and secret checks (NFR-SECRET-01, NFR-ENV-01).
- [x] Verify loading, connection and keyboard recheck in Chromium. Verify the mobile failure state and successful retry against live FastAPI.

**Evidence** — The project owner ran Playwright in Mac Terminal on December 21, 2026 at 10:09 PM EST. The HTML report for `connectivity.spec.ts` recorded six passes in 8.9 seconds. Both Chromium scenarios and the HTTP contract each passed twice on the first attempt. No failures, flaky results, skips or runner retries were recorded. This closes the verification gap from the restricted runner, where macOS denied browser startup. See the [repeat verification instructions](README.md#quality-checks).

Earlier checks passed with a clean install from both lockfiles, eight Pytest tests, seven Vitest tests, linting, formatting, type checks, the production build and the client asset scan. Phase 2 received separate implementation approval.

**Pass** — Clean setup starts both applications, health returns HTTP 200 with the expected schema, the UI displays the result, and all checks pass with zero detected credential exposure.

## Phase 2 — Identity and storage

**Depends on** Phase 1. Use backend-mediated Firebase emulator exchange and server-managed opaque sessions. See the [verification matrix](docs/phase-2-verification.md) and [local policy](docs/privacy.md). Approve retention and deletion policies before any real student data is stored.

- [x] Add PostgreSQL migrations, verified identity mapping, owner-scoped repositories, profile and preferences.
- [x] Run migration tests against an empty disposable PostgreSQL database, mocked authentication tests and two-user isolation tests (FR-PROFILE-01, NFR-AUTH-01, NFR-SESSION-01, NFR-DATA-01).
- [x] Verify registration through deletion and anonymous redirects in Chromium. Rerun the Phase 1 browser suite. Require all quality checks to pass.
- [x] Record temporary owner acceptance of the three local tooling advisories and conditional approval to merge PR #5 after final verification.

**Pass** — Clean migration succeeds, preferences persist, all invalid sessions fail and no cross-user read or write succeeds.

## Phase 3 — Academic records and availability

**Depends on** Phase 2. **Phase 3 complete** — Effective upon merge of [PR #6](https://github.com/BirGeb23/SemesterFlow-AI/pull/6) into main after the owner’s conditional approval and [final verification](docs/phase-3.md). Phase 4 implementation requires separate approval. Hosted checks cover Stages A and B only.

- [x] Implement terms, courses, assignments, editable estimates, subtasks, work logs, availability and protected time.
- [x] Run API persistence tests, Vitest form checks and Playwright manual entry through partial completion (FR-COURSE-01, FR-WORK-01, FR-WORK-02, FR-WORK-03, FR-WORK-04, FR-WORK-05, FR-TIME-01).

**Pass** — All records round-trip correctly, duplicate logs add zero minutes, cycles are rejected and overnight sleep persists.

## Phase 4 — Deterministic scheduling

**Depends on** Phase 3. [Phase 4 implementation and verification](docs/phase-4.md) in [PR #7](https://github.com/BirGeb23/SemesterFlow-AI/pull/7). **Phase 4 complete effective on merge** after successful personal review and satisfaction of the authorized verification conditions.

- [x] Implement interval normalization, placement, independent constraint validation, drafts and transactional activation.
- [x] Run frozen-clock Pytest cases, timezone and interval fixtures, concurrent activation tests and browser preview/rejection flows (FR-PLAN-01, FR-PLAN-02, FR-PLAN-03, FR-PLAN-04, FR-PLAN-05, FR-WORK-02, FR-WORK-03, FR-WORK-05, NFR-TIME-01, NFR-STATE-01).
- [x] In Playwright, create a course and assignment, enter an estimate and availability, generate and review sessions, activate, reload and verify the saved schedule. Advance the test clock without recording progress and verify demand is unchanged.

**Pass** — All known feasible baseline cases place 100% of demand on time. The two-window shortage fixture places 120 of 180 minutes. The unequal-window regression places 100 of 100 minutes. All 85 feasible two-window inputs complete and all 20 restricted cases respect daily limits. Empty or incomplete results fail feasible fixtures. Identical inputs yield identical allocations. Zero hard violations, zero unexplained missing minutes and at most one active plan per student across the test suite.

## Phase 5 — Workload and deadline risk

**Depends on** Phase 4. **Complete on merge of [PR #8](https://github.com/BirGeb23/SemesterFlow-AI/pull/8).** The owner personally reviewed the application and formally approved [the implementation, verification evidence and limitations](docs/phase-5.md). Immediate cross-tab invalidation remains a future improvement.

- [x] Calculate shared capacity, slack, overdue work and shortfall evidence. Display reasons and refresh risks after changes.
- [x] Compare synthetic cases with independently known outcomes and test each threshold in the API and UI (FR-RISK-01, FR-RISK-02).

**Pass** — Detect every labeled cumulative deficit in the fixed regression set, including the two-hour shared deficit. Make zero false impossibility claims on known feasible fixtures.

## Phase 6 — Academic Recovery Mode

**Depends on** Phase 5. **Complete on merge of [PR #9](https://github.com/BirGeb23/SemesterFlow-AI/pull/9).** The owner personally tested and formally approved [Academic Recovery Mode](docs/phase-6.md). The synchronized verification passed 52/52.

- [x] Revalidate the exact recovery proposal against the latest academic state inside the activation transaction. A previous risk assessment cannot authorize activation. Reject stale proposals and require a new review.

- [x] Capture disruptions, recalculate unfinished work, preserve valid locks, compare versions and support rejection or activation.
- [x] Test missed sessions, illness-related lost time, changed deadlines, effort revisions and impossible recovery with Pytest and Playwright (FR-REC-01, FR-REC-02, FR-REC-03, FR-REC-04).
- [x] Extend the Phase 4 Playwright journey. Log partial work, miss a session, reduce availability, preview a recovery, compare risks, reject, regenerate, approve and reload. Verify the new version and identical recorded progress without Gemini.

**Pass** — All disruption fixtures preserve progress, protected time and valid locks. Reject changes no active plan. Applying twice produces one replacement. Every shortfall is visible in the comparison.

## Phase 7 — Verified AI assistance

**Depends on** Phase 6, merged in PR #9. [Review evidence and open gates](docs/phase-7.md).

- **7A · Accepted.** The owner completed personal review. Offline scope is complete effective on merge of [PR #10](https://github.com/BirGeb23/SemesterFlow-AI/pull/10). Phase 7 remains open.
- [x] Verify simulated text and brief intake, consent, evidence, corrections, duplicates, atomic confirmation, editable steps and effort, freshness, cleanup and migration 0008. All 34 local journeys passed twice.
- [x] [Additional offline engineering](docs/phase-7-offline.md#owner-acceptance) accepted after 16/16 personal checks and complete effective on merge of [PR #12](https://github.com/BirGeb23/SemesterFlow-AI/pull/12). The rubric is verified. Generic suggestions missed the quality target.

- [ ] PDF ingestion is deferred and unfulfilled pending enforceable isolation and separate dependency approval.
- [ ] **7B · Deferred.** Establish provider eligibility, approve a synthetic evaluation plan and authorize any spend separately. Mock-only operation continues at $0 authorized expenditure.
- [ ] **7C · Pending.** Require real model evidence, resolved eligibility and explicit integration acceptance. The simulated results cannot satisfy this gate.

**Pass** — No unconfirmed academic writes or document-triggered tools. Only verified selected items persist once. Temporary files are removed on every tested exit path. Manual recovery works offline from Gemini.

## Phase 8 — Function-calling agent

**Approved Phase 8A dependency exception.** Phase 7 remains open (7B deferred, 7C pending). Within 8A only [offline read-only tools](docs/phase-8a.md) may overlap. Final Phase 8 acceptance still requires Phase 7 completion. For 8A only offline reads, typed mock calls, authorization, validation, evidence and a local review are authorized. All later milestones require separate approval.

**Approved Phase 8B exception.** In addition to the unchanged 8A reads, allow only local synthetic scripted Gemini calls to `generate_schedule` and `generate_recovery_plan` following separate authenticated student intent for that exact draft. Only owner-bound draft versions, associated sessions, recovery events and reconciliation reads are authorized. Decisions and progress remain student-only. Require replay, rollback and restart verification on schema 0008 before UI work. Phase 7B stays deferred and 7C pending. Final Phase 8 acceptance requires completed Phase 7.

**8B offline engineering accepted** — [Implementation, limits, evidence and walkthrough](docs/phase-8b.md). The schema checkpoint passed before UI work. Five reads and two student-requested proposal tools are complete on merge of [PR #14](https://github.com/BirGeb23/SemesterFlow-AI/pull/14). Personal review accepted (22/22). The owner conditionally accepted the offline instrumentation limitation. The 32 MiB successful trace remains unverified and must be revisited before release. The [temporary Auth-only security decision](docs/phase-8b-security.md) expires by 2027-01-30T04:24:10Z. Reassessed at closure. The next phase review terminates temporary acceptance even before that deadline.

**8C · Student-approved academic actions** — Planning only after successful 8B merge and verification. Reassess security before proceeding. Candidate actions require a separate scope decision and dependency exception while Phase 7 remains open. No implementation authorized.

**Depends on** Phase 7 for final acceptance. The owner accepted [Phase 8A](docs/phase-8a.md#owner-acceptance), complete on merge of [PR #13](https://github.com/BirGeb23/SemesterFlow-AI/pull/13). Final Phase 8 acceptance is pending.

- [ ] Register read and proposal functions with scoped authorization, validated arguments and bounded execution.
- [ ] Test tool routing, fabricated IDs, unknown tools, retry limits and a conversational recovery preview through Playwright with scripted provider responses (FR-AGENT-01, NFR-TOOL-01).

**Pass** — The agent reports the deterministic result, performs zero unauthorized actions, stops within configured bounds and cannot activate its own proposal. All seven core workflows pass together.

## Phase 9 — Optional Google Calendar integration

**Deferred beyond the core MVP. Depends on** Phase 8 and separate integration authorization. May be skipped.

- [ ] Design scoped OAuth, encrypted token storage, exact change previews, approval, revocation and retry reconciliation.
- [ ] Run fake-provider tests for rejected, stale, modified, duplicate and partially failed operations, disconnect and unrelated events (FR-CAL-01).

**Pass** — Zero unapproved or unrelated event writes. Replays produce zero duplicates. Partial failures identify each affected operation.

## Phase 10 — Release preparation

**Depends on** Phase 8. Include Phase 9 tests only if that integration is enabled.

- [ ] For the intended US release, review the student timezone experience. Subject to separate implementation approval, suggest the browser or device IANA zone, let students confirm or choose another zone and keep it editable in Account. Support US zones without requiring GPS or using timezone as evidence of geographic eligibility. Verify UTC storage, DST gaps and repeated hours, and unchanged confirmed deadline instants after a preference change (FR-PROFILE-01, NFR-TIME-01).
- [ ] Review accessibility, performance, data export and deletion, documentation, privacy and operational readiness. Agree on performance budgets before benchmarking.
- [ ] Run full regression, keyboard and mobile browser checks, export isolation, deletion and clean setup tests (NFR-UX-01, NFR-DATA-01). Rehearse evaluation calculations on synthetic data.

**Pass** — All critical journeys and security checks pass, zero unresolved release-blocking defects, performance meets agreed budgets, and deletion/export tests show no other student's data. Publish a readiness report for review. Deployment is separate.

## Common quality gates

From Phase 1, check accessible names and keyboard operation on each new screen. Use Pytest for pure calculations and API/database integration, Vitest with React Testing Library for UI states and Playwright for critical journeys. Mock provider traffic in routine tests. Use deterministic synthetic fixtures. Target at least 90% line coverage in scheduling and recovery modules once introduced and 80% backend coverage overall. Coverage cannot excuse a failed invariant. Run applicable earlier checks at every gate. GitHub Actions is proposed for later authorized CI setup.

At each handoff record evidence, failed or skipped checks, decisions and remaining risks. Obtain approval before the next phase. Evaluate product outcomes using the [proposed study methods](docs/requirements.md) only after consent and evaluation design review.
