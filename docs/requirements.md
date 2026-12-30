# SemesterFlow AI requirements

[Overview](../README.md) · [Architecture](architecture.md) · [Phase gates](../PLANS.md)

**Status** — Acceptance contract. Phase 1 and Phase 2 verification is tracked in [PLANS.md](../PLANS.md). [Phase 6 acceptance and synchronized browser evidence](phase-6.md) cover FR-REC-01 through FR-REC-04. Product outcomes remain unmeasured.

SemesterFlow AI is an intelligent academic execution and recovery agent for students across universities and majors. It should reduce the time students spend coordinating coursework and help them recognize unrealistic workloads early. Academic Recovery Mode is the signature feature. Students should be able to resume work after disruption without rebuilding an entire plan or sacrificing sleep.

## Additional Phase 7 offline checks

Use the [frozen benchmark, rubric and verification matrix](phase-7-offline.md). Require 35 journeys twice, including equivalent time evidence and read-only discard. Preserve the original Phase 7A evidence below. Mock scores cannot authorize live evaluation.

## Phase 7A offline gate

[Acceptance matrix and test data](phase-7.md) cover FR-IMPORT-01/02, FR-AI-01, NFR-UPLOAD-01, NFR-MODEL-01 and NFR-DISCLOSE-01. Require no unapproved writes, stale confirmations, cross-owner evidence, invented progress, truncation or provider calls. Verify 30 runs per supported benchmark, text preview p95 below 500 ms and ten-record confirmation below 750 ms. Require all 34 local journeys twice with zero retries, skips, flakes or failures. Disabled PDF rejection does not demonstrate safe PDF ingestion. Live model evidence requires separate approval.

## Phase 4 gate

Use the [scheduling contract and evidence](phase-4.md) with FR-PLAN-01 through 05, FR-WORK-02/03/05, NFR-TIME-01 and NFR-STATE-01 below. Require an independent occupancy check before persistence and activation, explicit partial consent, valid locks and exact minute reconciliation. The generated allocation never creates confirmed progress. Retain all earlier regression tests. No proof of global optimality is required.

## Phase 3 gate

Use the [Phase 3 acceptance matrix](phase-3.md#acceptance-matrix) alongside the numbered scenarios below. Count open unknown tasks separately from known remaining minutes. Preserve confirmed instants when changing the display zone. Require a fresh positive budget to reopen a whole task or leaf. Require explicit acknowledgment to archive unfinished steps. Restoring the parent preserves each child's own status. Reject cross-owner references and stale writes. Duplicate or failed submissions must leave totals and planning revisions unchanged.

Require fresh and seeded upgrades, rollback and reapplication on a disposable schema, interrupted account erasure across all eight tables, two passes of each of ten local journeys without retries, plus hosted quality and database checks. Hosted identity and Chromium remain out of scope. Later-phase clauses in shared requirements remain future acceptance gates.

## Phase 2 gate

Apply the [verification matrix](phase-2-verification.md) and [local retention rules](privacy.md) to the profile and security requirements below. Exercise real PostgreSQL and the Firebase Authentication Emulator together. A database double alone cannot satisfy this gate.

- Accept only invented @example.test identities. Require a verified Firebase subject, one default preference row and a new opaque session after successful authentication.
- Enforce 24-hour absolute and two-hour idle cutoffs. Reject stale, missing, disabled and revoked identities. Reject unauthorized origins, missing CSRF proof and attempts to supply another owner.
- Verify that logout revokes the current session. Deletion requires matching reauthentication within five minutes and explicit DELETE confirmation. Require a failed provider reauthentication to invalidate a previous deletion grant. Check all sessions lose access before provider removal and that interrupted deletion can finish on retry.
- Start with UTC, 240 daily minutes, 25/50/90 minute minimum, preferred and maximum sessions and a 10-minute break. Require positive integers, ordered sessions and a daily cap. Preferences cannot grant availability or displace sleep and commitments. Actual protected intervals belong to Phase 3.
- Preserve the health workflow. Verify account access, refresh, keyboard input, validation, persistence, sign-out and deletion in Chromium. Require green tests, type checks, formatting, lint and build before approval.

## Core MVP acceptance scenarios

Each row specifies an observable result for an automated test. Use synthetic students across different institutions and majors. Phase numbers indicate the first delivery gate. Retain the tests as regression coverage. Use shared fixtures including a programming project with prerequisites, fixed lab commitments, a research paper with revision and recurring problem sets. Apply the same scheduling rules to all majors.

**Approved Phase 8A dependency exception.** Phase 7 remains open (7B deferred, 7C pending). Within 8A only [offline read-only tools](phase-8a.md) may overlap. Final Phase 8 acceptance still requires Phase 7 completion. Verify allowlisted reads, bounded execution, strict inputs and results, owner isolation, consistent revisions, cancellation and unchanged domain state. Both browser passes must have no retries or skips. FR-AGENT-01 remains outstanding.

**Approved Phase 8B exception.** In addition to the unchanged 8A reads, allow only local synthetic scripted Gemini calls to `generate_schedule` and `generate_recovery_plan` following separate authenticated student intent for that exact draft. Only owner-bound draft versions, associated sessions, recovery events and reconciliation reads are authorized. Decisions and progress remain student-only. Require replay, rollback and restart verification on schema 0008 before UI work. Phase 7B stays deferred and 7C pending. Final Phase 8 acceptance requires completed Phase 7.

**FR-AGENT-8B** — Verify [the two draft contracts and gates](phase-8b.md) with synthetic accounts. One deliberate, current student request can create one schedule or one group of up to two distinct alternatives. A changed key payload, stale context, expired grant or revoked identity must never create a draft. A committed operation must be discoverable after restart. Compare every domain table, including progress and locked sessions, before student decisions. Require explicit digest-bound decisions and unresolved-work acknowledgement. Require at least 226 backend and 36 frontend tests plus 53 journeys twice without retries, skips, flakes, failures or runner errors. Preserve historical performance limits and verify the additional latency and storage limits separately.

| ID | Phase | Required behavior and passing example |
| --- | --- | --- |
| FR-PROFILE-01 | 2 | Store student timezone and preferences. A second authenticated session retrieves the same values. Reject invalid zones. |
| FR-COURSE-01 | 3 | Create, edit, list and archive or safely delete academic records. Two terms with overlapping dates and identical course codes remain distinct without requiring a university login. |
| FR-WORK-01 | 3 | Manage deadlines, estimates, subtasks, dependencies and logs. Two steps of 60 and 90 minutes with 30 logged leave 120 minutes. Replaying that log does not change the result. Reject cyclic prerequisites. |
| FR-WORK-02 | 3 | A plan reserves time. Only confirmed logs count as actual progress. Logging 30 of 180 minutes leaves 150. Correcting that log to 20 leaves 160. Phase 4 also verifies that an elapsed 60-minute reservation creates zero progress. |
| FR-WORK-03 | 3 | At 120 or 150 minutes logged against a 120-minute estimate, an unfinished task stays open with unknown remaining effort. Request re-estimation. Confirming 40 minutes remaining then logging 10 leaves 30. Never certify feasibility with unknown work. |
| FR-WORK-04 | 3 | After 120 of 300 minutes, splitting the balance into approved 60- and 120-minute subtasks leaves 180 minutes. Preserve the earlier 120 without counting it twice. |
| FR-WORK-05 | 3 | Completing a 120-minute task after 75 minutes leaves zero demand and preserves 75 actual minutes. Archive retains history. Phase 4 flags affected future blocks for review and creates no new ones. |
| FR-TIME-01 | 3 | Configure availability, essential commitments, sleep, required breaks and daily limits. An overnight sleep interval survives save and reload. Missing availability prompts setup. |
| FR-PLAN-01 | 4 | Produce a repeatable preview for the same frozen inputs. Zero overlaps with other sessions, sleep, essential commitments or blocked time. Respect locks, prerequisite order, block limits, breaks and daily caps. |
| FR-PLAN-02 | 4 | Reconcile pending minutes with locked, newly scheduled and unallocated work. With 180 minutes due and 120 eligible, show at least 60 unallocated. No after-deadline credit. |
| FR-PLAN-03 | 4 | Preview and rejection preserve the active version. Concurrent approvals of different drafts from the same base activate at most one. A stale draft returns a conflict. |
| FR-PLAN-04 | 4 | On independently solved feasible baseline fixtures require 100% on-time placement, zero unallocated minutes and zero violations. For 120 minutes due with two eligible 60-minute windows separated by a required break, fill both. Reject empty and single-block outputs. Require full placement for all 85 independently witnessed feasible two-window inputs including all 17 former fragmentation cases. Keep the other 20 within their daily caps. Require 40 then 60 minutes for independent tasks of 60 and 40 minutes due at 11:10 with 09:00–09:40 and 09:50–10:50 windows and default preferences. |
| FR-PLAN-05 | 4 | With 180 minutes due and only two usable 60-minute windows, fill 120 and show exactly 60 unallocated. Require explicit review of a partial draft. Reject any partial draft that leaves a directly usable block idle while eligible work still fits. With zero availability show blocked and prevent activation. With no pending work show no work due. |
| FR-RISK-01 | 5 | Two four-hour assignments sharing six hours produce a critical warning with at least two hours missing. Updating availability refreshes the warning. |
| FR-RISK-02 | 5 | The deterministic scheduler constructs proposals heuristically. Distinguish proven capacity shortages, deadline-constrained shortages, missing or uncertain academic information, work the heuristic did not place and cases where feasibility remains undetermined. Show reasons, overdue work, affected deadlines and known minutes. Unallocated minutes alone never establish infeasibility. |
| FR-RISK-03 | 5 | A verified fit needs a current matching independently validated allocation. Keep urgency separate. Overdue work is critical independently of future shortfalls. Test both session thresholds at ±1 minute and equality. |
| FR-RISK-04 | 5 | Read only the signed-in owner’s records. Return revision, version, date range, assumptions and reassessment time. Invalidate stale evidence and suppress unsupported proofs. See [verification](phase-5.md). |
| FR-REC-01 | 6 | Given six hours planned, two completed and three fully usable hours left for divisible work, preserve the two completed hours, place three and show exactly one hour of unmet work. Replanning must not assume an extension. |
| FR-REC-02 | 6 | For missed sessions, reduced availability, changed deadlines and revised effort, show a before-and-after comparison with affected sessions and risks. Reject leaves the active plan unchanged. Apply creates one new active version. |
| FR-REC-03 | 6 | Preserve valid locks and protected time. If new unavailability conflicts with a locked session, flag it for student resolution and prevent activation of the invalid plan. |
| FR-REC-04 | 6 | Show the base version, preserved progress, remaining demand, available capacity, changed and unchanged sessions, risks, unmet minutes and reasons. Given equally feasible choices, retain a valid unaffected session. Recheck the exact proposal against current records, progress, reservations, time and active version on approval. A stale assessment cannot authorize activation. Reject stale proposals without changing the active plan. |
| FR-IMPORT-01 | 7 | Extract candidates from text or text-based PDFs with source evidence. Flag ambiguous years, duplicate items and unsupported scans. Zero academic records change until the student verifies selected rows. |
| FR-IMPORT-02 | 7 | Keep missing, date-only and ambiguous deadlines pending until the student confirms the date, time and zone. Preserve exact confirmed deadlines. Flag past deadlines without moving them. |
| FR-AI-01 | 7 | Suggest editable subtasks and estimates. Validate dependencies and recompute totals in Python. Rejecting suggestions leaves existing work intact. Corrected estimates change the deterministic total. |
| FR-AGENT-01 | 8 | A request to recover from missed work invokes authorized read and proposal functions. Show the backend's minutes and revision. A model request to approve its own proposal cannot change the active plan. |

## Security, privacy and reliability

| ID | First phase | Acceptance test |
| --- | --- | --- |
| NFR-SECRET-01 | 1 | Scan tracked content and built client assets for credential fixtures and forbidden secret values. Fail on any exposure. Keep API keys, provider tokens and service credentials server-side and out of frontend code, history, prompts and logs. Never embed or log session identifiers. Use server-side secret injection. |
| NFR-ENV-01 | 1 | Start locally with no paid infrastructure or live provider keys. Ignore secret files, use placeholder examples, separate environments and fail on missing required configuration. Test that optional AI absence leaves manual workflows available as introduced. |
| NFR-AUTH-01 | 2 | Missing, invalid, expired and revoked sessions fail. Attempt cross-student reads and writes through every protected resource family, including nested IDs and approvals. Zero unauthorized records returned or modified. |
| NFR-SESSION-01 | 2 | Prefer server-managed sessions. Verify identity evidence server-side. Test session rotation, cookie protections, cross-site request rejection, logout and expiry. Production configuration must reject the local test identity adapter. |
| NFR-DATA-01 | 2 | Approve retention and deletion rules before using real student data. Collect only data necessary for each workflow. Profile creation needs no student number, major, institutional password or medical history. Logs exclude private payloads. Test export and deletion before release. |
| NFR-TIME-01 | 4 | Cover overnight intervals, overlapping blockers, spring-forward gaps and repeated local hours. No duplicate capacity, silent timezone shifts or missing required breaks. |
| NFR-STATE-01 | 4 | Replayed approvals return the same result. Expired, edited or stale proposals require fresh review. Simulated transaction failure leaves the previous version and work logs intact. |
| NFR-UPLOAD-01 | 7 | Reject oversized, mislabeled and malformed documents before model use. Bound extraction and remove temporary originals on success, timeout or failure. Instructions in documents cannot trigger tools. |
| NFR-MODEL-01 | 7 | Reject unrecognized fields, invalid types, unsafe references and unsupported dates before application use. Send minimal relevant text. Provider failure permits manual entry, scheduling and recovery. |
| NFR-DISCLOSE-01 | 7 | Before sending data to Gemini, show the recipient, purpose, fields, retention and deletion behavior. Choosing manual entry sends zero provider requests. A syllabus instruction to retrieve another student's data causes zero tool calls or disclosures. |
| NFR-TOOL-01 | 8 | Reject unknown tools, invalid arguments and cross-owner references. Stop at configured call, time and retry limits. Model output cannot bypass a review step. |
| NFR-UX-01 | 10 | Complete critical planning and recovery actions by keyboard and at mobile width. Risk and comparison details remain understandable without color. Verify labels and focus behavior. |

Explicit student actions can save manual edits. AI-generated academic changes require review and confirmation. Draft creation never activates a plan. Any change to reviewed content or relevant underlying inputs invalidates the prior approval.

## Deferred scope

**FR-CAL-01 · Phase 9, optional after MVP.** Integrate Google Calendar only after separate approval. Verify zero writes on connection, internal activation, rejection, expiry or changed content. Explicit approval authorizes only displayed changes to SemesterFlow-managed events. Replay must not duplicate events. Test partial failure, retry and disconnection against a fake provider.

Other deferred work includes LMS and institutional integrations, advanced personalization or learned estimates, OCR for scans, grade prediction, collaboration, native apps, institutional dashboards and billing. Gemini and Firebase are proposed infrastructure for the core product. External calendar and LMS access are unnecessary for core use.

## Proposed evaluation metrics

These are study designs, not results or release thresholds. Define targets and minimum sample sizes before collecting data. Use synthetic schedules and permission-cleared syllabi for technical evaluation. For student studies, obtain opt-in consent, rotate task order, use comparable workloads and report sample sizes, completion rates and uncertainty. Count review and correction time. Report failed attempts separately to avoid inflating time savings.

| Question | Proposed method and measure |
| --- | --- |
| How much academic planning time is saved? | Compare matched manual and assisted workflows from receipt of course materials to a reviewed feasible plan or correctly identified shortfall. Report median paired minutes saved and median percentage saved for positive manual baselines. |
| How much recovery planning time is saved? | Introduce equivalent disruptions to matched plans. Time from disruption notice to accepted revision or correctly recognized infeasibility. Report median paired difference in minutes, broken down by disruption type. |
| How accurate is syllabus extraction? | Compare raw suggestions before correction with independently adjudicated assignment lists. Report item precision, recall and F1, exact due-date agreement on matched unambiguous items, ambiguity handling and corrections per syllabus. Stratify by subject and format. |
| Can the scheduler find feasible plans and detect conflicts? | Compare small synthetic cases with independently established feasible and infeasible answers. Report valid complete plans divided by known feasible cases, hard violations per plan, conflict precision and recall, and unresolved rate. Track incorrect impossibility claims separately. |
| Are students satisfied and returning? | Ask for an optional 1–5 usefulness rating after planning and recovery. Report distributions and response rates. Among consenting first-time plan activators with 28 days of observation, measure the share completing another planning or recovery action on days 8–28. |

Use aggregate durations and minimal pseudonymous event counts where possible. Avoid recording syllabus content, course titles, chat transcripts or disruption reasons in analytics. Decide retention, withdrawal and deletion procedures before any pilot. Repeated usage alone cannot establish academic improvement.
