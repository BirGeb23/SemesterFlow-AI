# SemesterFlow AI architecture

**Local identity, academic records, scheduling and workload analysis** · [Engine, activation and data contract](phase-4.md) · [Implemented schema, API and tests](phase-3.md). [Phase 6 recovery](phase-6.md) reuses the scheduler and evidence analyzer. [Phase 7A](phase-7.md) implements simulated text review and assisted estimates. Live AI and calendar sections describe future work.

[Overview](../README.md) · [Requirements and tests](requirements.md) · [Delivery plan](../PLANS.md)

## Design boundaries

Academic Recovery Mode needs a trustworthy record of completed work and an explainable account of remaining capacity. A modular monolith keeps plan activation and progress updates within one database transaction boundary. A single repository will contain a separate web application and API. Start with synchronous services and a pure Python scheduler. Defer queues, microservices and OR-Tools until measured latency or missed feasible schedules justify them.

| Proposed location | Responsibility |
| --- | --- |
| frontend/src/app, features, components | Next.js App Router, React, TypeScript, Tailwind CSS and shadcn/ui. Render academic records, review forms, schedule comparisons and accessible risk explanations. |
| backend/app/api/v1, schemas | FastAPI routes, Pydantic contracts and OpenAPI. Reject invalid payloads and expose consistent errors. |
| backend/app/core | Configuration, authenticated principal, authorization helpers, request limits and redacted diagnostics. |
| backend/app/services | Coordinate workflows, enforce ownership, validate business rules, manage approvals and transaction boundaries. |
| backend/app/models, repositories, db | SQLAlchemy mappings, owner-scoped queries and PostgreSQL transactions. Alembic migrations live under backend/migrations. |
| backend/app/scheduling | Pure calculations for remaining work, eligible intervals, placement, invariant checks and risk evidence. |
| backend/app/scheduling/recovery.py | Compare the active plan with new constraints, call the same scheduler and calculate a change summary. |
| backend/app/ai | Gemini adapter, prompts, strict output schemas, proposal validation and a small registry of permitted tools. |
| backend/app/integrations | Provider-specific adapters. Google Calendar is deferred. No calendar permissions in the core MVP. |

The greedy-3 scheduler tries bounded adjacent session exchanges and same-task consolidation before independent validation. The scheduler accepts a snapshot and returns data. It has no access to the network, database, model or implicit current time. This lets tests reproduce a disrupted week exactly. Reusable terms, student-defined course labels, flexible assessment types and local time rules avoid assumptions about universities, disciplines, credit systems or semester length.

```mermaid
flowchart LR
    UI[Next.js review and explicit approval] --> API[FastAPI identity and authorization]
    API --> S[Application services]
    S --> DB[(PostgreSQL)]
    S --> R[Academic Recovery Mode]
    R --> P[Shared Python scheduler and risk checks]
    S --> P
    S --> A[AI adapter and tool validation]
    A <--> G[Gemini]
    A --> V[Validated drafts for student review]
    V --> UI
```

## Local development and identity

Run Next.js, FastAPI and PostgreSQL locally. Use synthetic accounts and scripted provider responses so the manual prototype needs no paid service, cloud project or live model. Keep development, test and production configuration separate. Ignore local secret files, supply only placeholders in `.env.example`, and validate settings at startup. Fail closed for missing required identity settings or a test identity adapter outside local development and tests. Missing optional AI settings disable AI features with a clear message. Never expose keys through public build variables.

## How a local account works

1. Next.js renders registration and sign-in forms. A same-origin rewrite forwards identity requests under `/api/v1` to FastAPI on loopback. The Phase 1 status check still contacts the configured public API directly. The account route redirects visitors without a cookie. A cookie alone never authorizes data access.
2. FastAPI restricts emulator origins to loopback and checks the exact browser Origin, a matching CSRF header and cookie, request size and input. Registration, login and reauthentication share a rolling limit of 30 attempts per minute per process. This is for one local developer and resets on restart.
3. Firebase handles passwords. FastAPI calls the Auth emulator over REST. The Admin SDK checks the returned token in emulator mode. FastAPI checks the demo audience, UID, expiry and email. Emulator evidence is local-only and cannot prove a production identity. Provider tokens are discarded.
4. PostgreSQL stores durable data. SQLAlchemy translates Python objects to SQL, Psycopg sends it to the local server and Alembic applies versioned schema changes before startup. A transaction groups the user's profile, initial preferences and session. Uncommitted changes roll back on error. An interrupted first sign-up may leave a provider identity that can finish provisioning at sign-in.
5. FastAPI sends a random 32-byte opaque value in a host-only HttpOnly SameSite=Lax cookie at path /. Secure is enabled for HTTPS. Only local loopback development uses HTTP. The browser sends it automatically. PostgreSQL holds its SHA-256 digest. Rotation replaces the current browser session. Other devices retain their own sessions until revoked.
6. Every protected request checks expiry, last activity, revocation, owner status and Firebase account validity. A locked owner row serializes changes. FastAPI derives the profile and preferences from that owner. The session establishes identity and never authorizes future academic or external changes. See [retention and deletion](privacy.md).

## Identity API

Use JSON and the prefix `/api/v1`. For every mutation fetch a fresh CSRF response and send its value in `X-CSRF-Token`, with cookies and the exact configured browser Origin. Responses use no-store. Only the explicit local emulator mode registers these routes.

| Method and path | Body or result |
| --- | --- |
| GET /auth/csrf | 200 with csrf and matching HttpOnly cookie |
| POST /auth/register, /auth/login | email and password. 201 or 200 with authenticated true and rotated cookies |
| POST /auth/logout | Empty JSON object. 204 clears cookies and revokes current session |
| POST /auth/reauthenticate | Same credentials. 204 grants five minutes to confirm deletion. Rejected or unavailable provider exchanges clear the previous grant |
| GET /me, PATCH /me | 200 with id, timezone and account_status. Patch accepts only an IANA timezone |
| GET /me/preferences, PATCH /me/preferences | 200 with all durations. Patch a nonempty subset of daily_limit_minutes, minimum_session_minutes, preferred_session_minutes, maximum_session_minutes, break_minutes |
| DELETE /me | Send `{"confirmation":"DELETE"}` after reauthentication. 204 when complete or 202 when restricted and pending cleanup |

Identity failures return a safe detail message. Expect 401 for denied authentication, 403 for missing mutation proof or stale confirmation, 413 for invalid body length or more than 8192 bytes, 422 for invalid input, 429 for rate limits and 503 for provider or storage unavailability. The broader error format below is planned.

## Relational model and later proposals

Use UUID primary keys, foreign keys, indexed owner and deadline lookups, nonnegative integer minutes and increasing interval endpoints. Persist instants as TIMESTAMPTZ and recurring wall times with an IANA timezone. Retain unresolved date-only input for review before it becomes a deadline. Child ownership follows its parent. Enforce matching owners across references with scoped lookups and composite constraints where applicable.

| Entity | Relationships and important attributes |
| --- | --- |
| users | Unique Firebase UID, UUID primary key, time zone, indexed account status, timestamps and planning revision. No student number required. |
| student_preferences | One per provisioned user with cascading owner primary key. Daily limit, block bounds, preferred duration and required break. Preferred hours are deferred. |
| auth_sessions | Many per user with cascading indexed owner key, unique token digest, creation and reauthentication times, indexed last activity, expiry and revocation. |
| academic_terms | Many per user. Label and start/end dates, potentially overlapping. |
| courses | Many per term. Student-defined name and optional code. |
| assignments | Many per course. Title, due instant, priority, estimate, status and revision. |
| subtasks | Many per assignment. Title, remaining-effort inputs, order and completion state. |
| subtask_dependencies | Directed prerequisite pairs within one assignment. Reject cycles and self-links. |
| availability_rules | Many per user. Local weekday, interval, effective dates, zone and kind including protected sleep. |
| commitments | Many per user. Essential obligations, exceptional unavailability or fixed breaks with concrete intervals. No medical reason needed. |
| work_logs | Many per assignment, optional matching subtask. Source sessions are deferred. Actual minutes, timestamp and unique submission key. Independent of plan replacement. |
| schedule_versions | Many per user. Draft, active, superseded or rejected, base revision, input reference, algorithm version and unallocated minutes by task. Unique active version per user. |
| study_sessions | Many per version. Assignment, optional matching subtask, interval, stable logical reference, lock and revision. Attendance is deferred. |
| recovery_events | Link an owner and disruption interval to the previous version and proposed replacement. Record decision and changed sessions. |
| syllabus_imports | Many per course. Owner-bound text intent, target IDs, source and consent fingerprints, upload key and expiry. Excerpts live on pending proposal rows. Avoid retaining originals. |
| ai_proposals | Many per user. Typed candidate payload, optional import reference, base revision, expiry, decision and applied result reference. |
| calendar_connections | Deferred. Owner, provider, granted scopes and reference to encrypted credentials. |
| calendar_change_sets | Deferred. Connection, source version, exact operations, approval state, expiry and per-operation results. |
| calendar_event_links | Deferred. Map stable session references to provider event IDs and sync state within a connection. |

```mermaid
erDiagram
    USERS ||--o{ ACADEMIC_TERMS : owns
    ACADEMIC_TERMS ||--o{ COURSES : contains
    COURSES ||--o{ ASSIGNMENTS : contains
    ASSIGNMENTS ||--o{ SUBTASKS : decomposes
    ASSIGNMENTS ||--o{ WORK_LOGS : records
    USERS ||--o{ SCHEDULE_VERSIONS : reviews
    SCHEDULE_VERSIONS ||--o{ STUDY_SESSIONS : contains
    ASSIGNMENTS ||--o{ STUDY_SESSIONS : reserves
```

### Progress and lifecycle

A study session reserves capacity. Its attendance can move from planned to partial, attended or missed by student action. Elapsed time alone creates no work log. Actual progress comes from confirmed work logs, including partial work. Corrections replace the effective duration once. Marking a session attended and recording minutes must never duplicate a log. Only an explicit student decision completes an assignment or subtask. Finishing a subtask does not implicitly close its parent.

For an open task with a known estimate, remaining demand equals the applicable estimate less credited work. If the estimate is missing or exhausted, show unknown demand and request a new remaining estimate. Record the progress baseline at re-estimation so earlier minutes are not deducted again. A confirmed complete task has zero demand even if time remains in its estimate. Preserve logs and flag obsolete future reservations for review. A student may explicitly reopen the task.

An assignment uses either a whole-task estimate or the sum of its approved leaf estimates. Never add both. When splitting partially completed work, reconcile prior logs and confirm remaining estimates before switching modes. Preserve earlier logs for history without deducting them twice. Keep a task open if its time budget is exhausted but the student has not confirmed completion. Flag it for re-estimation.

Archive records with history by default. Reject destructive deletion while dependent work or plans exist. Archival preserves logs, removes future demand and flags affected sessions for review. Account erasure follows the separately approved privacy policy. Define retention, export and deletion rules before using real student data.

## Deterministic planning and risk

Phase 4 implements steps 1–5 below. See [the scheduling reference](phase-4.md) for actual ordering, limits, endpoints and lock semantics. The validator rebuilds minute occupancy from the snapshot. It uses no scheduler free-slot or ranking code. Steps 6 and 7 use [Phase 5 evidence and thresholds](phase-5.md). The read-only analyzer consumes saved inputs and independently checks any active plan.

1. Freeze the authenticated student's planning revision, clock, horizon, timezone, confirmed workload, progress, deadlines, dependencies and constraints. Include all relevant courses across terms.
2. Expand local intervals, including overnight sleep. Resolve daylight-saving gaps or ambiguous times explicitly. Merge overlapping availability and subtract the union of blocked intervals. Use half-open intervals so adjacent endpoints do not overlap. Stop for correction if protected constraints conflict with a lock.
3. Compute demand using the lifecycle rules above. Keep unknown work out of numeric totals and visible in the result. Reserve future locked sessions once against both calendar capacity and the appropriate pending work. A reservation is never completion.
4. Rank eligible work by least slack, earliest deadline, higher priority and stable ID. Allocate blocks respecting dependencies, session bounds, daily limits, fixed obligations, sleep and required breaks across task boundaries. Prefer earlier completion, preferred hours and fewer changes where feasible.
5. Independently validate the draft. Account for every pending minute as reserved, newly scheduled or unallocated. Report overdue and unknown effort separately. Never count late work as on time.
   A complete plan requires all in-scope work to be known and placed on time, with all constraints satisfied. An empty plan is valid as “no work due” only when nothing remains. If nothing fits, show a blocked result. If some work fits, label the draft partial and disclose every gap before approval. Never activate an empty draft over pending work. Reject an incomplete draft if a remaining eligible block can be inserted directly without violating any constraint. A short planning horizon cannot prove a shortage beyond its end. Test placement quality separately on independently solved fixtures.
6. For each deadline cutoff, compare cumulative demand due by then with a safe upper bound on eligible shared capacity. Count each interval once and account consistently for reservations. A positive excess proves at least that much shortfall. A greedy placement failure alone means unresolved placement. It does not establish impossibility.
7. Return sessions, unscheduled minutes, assumptions and risk evidence. Critical means overdue unfinished work or proven shortage. High requires very little slack. A heuristic gap alone cannot establish urgency. Moderate means limited buffer. Low requires sufficient buffer and a validated fit. Show missing inputs explicitly. Use the shortest and preferred session lengths as provisional margin cutoffs.

For example, two four-hour assignments sharing six eligible hours before the same deadline have a combined shortfall of at least two hours. Each assignment viewed alone could appear safe.

## Academic Recovery Mode and activation

The student reports lost availability, a missed block, changed effort or a changed deadline. Record confirmed progress separately. Rebuild from the current snapshot, retaining completed history and valid locks. Prefer preserving unaffected future blocks. Compare old and proposed times, moved or removed sessions, remaining minutes and risk changes. If no valid full plan exists, offer a clearly labeled partial plan or request corrected inputs. Never assume a deadline extension.

A recovery proposal identifies the base version and changed constraints, preserved progress, remaining demand, eligible capacity, unchanged, moved, removed and added sessions, risk changes, unknown or unallocated work and reasons. Preserve unaffected sessions when equally feasible. Include review, correction, rejection and explicit approval actions.

```mermaid
flowchart TD
    D[Disruption and confirmed progress] --> C[Recalculate demand and capacity]
    C --> P[Generate and validate revised plan]
    P --> B{Any valid placement?}
    B -->|No| X[Explain blockers or no remaining work]
    B -->|Yes| V[Compare complete or labeled partial proposal]
    V -->|Reject| K[Keep active version]
    V -->|Approve| T{Still current and valid?}
    T -->|Yes| A[Activate once]
    T -->|No| C
```

A draft may become active or rejected. Activation supersedes the prior active version. Stale or expired drafts require regeneration. AI and recovery proposals are pending until approved, rejected or expired. A changed proposal needs new approval. Preview writes only a draft. Rejecting it leaves the active plan unchanged. On approval, recheck ownership, expiry, exact proposal revision, elapsed time and current planning revision. In one transaction lock the student's planning record, revalidate constraints, supersede the old plan, activate the draft and record the decision. A changed input invalidates the preview. A duplicate approval returns the existing outcome. A failed transaction preserves the previous active version.

## AI and function calling

Before provider integration, review Gemini model selection, usage limits and data processing terms. Before transmission, explain the provider, purpose, fields sent, retention and deletion behavior, and offer manual entry. Keep uploaded and extracted text untrusted even when retrieved later by the agent.

**Independent evidence checks.** [The evidence service](../backend/app/services/evidence.py) verifies typed claims against normalized source lines without consulting the mock generator. The [offline benchmark](phase-7-offline.md) runs separately from HTTP, student records and production storage. Its local usage ledger exercises reservations with synthetic clocks only.

**Offline review in 0008.** The course or assignment disclosure component selects an existing target. FastAPI validates the session, Origin, CSRF and owner. Intake prepares in-memory text. The simulated adapter maps complete lines to typed evidence. Neither module opens URLs or uses provider credentials. The review service releases the owner lock while preparing or simulating, then rechecks identity, planning revision and import. Approval reuses ordinary assignment, step and dependency writes under a single transaction. The scheduler, risk analysis and recovery continue to read only saved records. See [routes, capacity and retention](phase-7.md).

**Future syllabus review after approval.** Accept bounded pasted text or text-based PDF uploads. Check file signatures, size, extracted length and processing time. Isolate parsing, disable active content and remote retrieval, and delete temporary files on success or failure. Send only necessary text to Gemini as untrusted content with tools disabled. Parse into strict candidates, check source evidence, dates, units, duplicates and course ownership. Mark unclear dates for correction. Students edit, select and confirm rows before a transaction writes assignments.

**Future decomposition after approval.** Gemini proposes actionable steps, dependencies and optional duration estimates. Validate types, bounds and dependency order. The backend computes totals and displays discrepancies for student review. Gemini cannot calculate authoritative remaining workload or certify feasibility.

**Approved Phase 8A dependency exception.** Phase 7 remains open (7B deferred, 7C pending). Within 8A only [offline read-only tools](phase-8a.md) may overlap. Final Phase 8 acceptance still requires Phase 7 completion. One emulator-only request binds a server session, owner lock, authoritative clock, timezone, revision and horizon across five read projections. No provider transport, proposal tools or domain writes.

**Approved Phase 8B exception.** In addition to the unchanged 8A reads, allow only local synthetic scripted Gemini calls to `generate_schedule` and `generate_recovery_plan` following separate authenticated student intent for that exact draft. Only owner-bound draft versions, associated sessions, recovery events and reconciliation reads are authorized. Decisions and progress remain student-only. Require replay, rollback and restart verification on schema 0008 before UI work. Phase 7B stays deferred and 7C pending. Final Phase 8 acceptance requires completed Phase 7.

**8B transaction boundary** — The emulator-only FastAPI controller issues a disposable scope for the authenticated session. A separate student request consumes it. No proposal route belongs to the read dispatcher. Release the initial user lock after capturing the planning snapshot, calculate and validate outside the write transaction, then resolve and lock the session and owner again. A revocation, erasure or edit committed first blocks persistence. If the final locks are taken first, the write commits or rolls back before the competing change. Account deletion still cascades. Cross-table key lookup under this lock and existing creation fingerprints distinguish manual and assisted calls. Use a fresh authenticated connection for an ambiguous commit. See [8B contracts and recovery](phase-8b.md).

**Agent loop.** Authenticate the student, select minimal context, ask Gemini for a typed tool request, validate the allowlisted name and arguments, authorize each referenced object, invoke the service, then return a minimal typed result for explanation. Cap tool calls, retries, time and payload size. Stop safely on invalid requests or provider failure. Render authoritative numbers from service responses.

| Tool class | Examples | Allowed effect |
| --- | --- | --- |
| Read | get_courses, get_assignments, get_schedule, get_deadline_risks, get_available_time | Return only the current student's scoped data. |
| Propose | suggest_subtasks, estimate_workload, generate_schedule, generate_recovery_plan | Produce reviewable drafts only. |
| Student action | Confirm import, approve proposal, activate schedule, apply recovery | Authenticated UI action outside the model's tool registry. |

No arbitrary SQL, shell, URL fetching or approval tools. Edits produce a new validated proposal. An internal plan requires its own activation even after approval of its input data. Gemini outages leave manual academic records, scheduling and recovery operational.

## HTTP contract

Phase 1 implements public `GET /api/v1/health` as a liveness check. It returns HTTP 200 and `{"status":"ok","service":"semesterflow-api"}` without checking a database or identity provider. The frontend checks the response and offers retry on failure. CORS restricts browser reads to configured origins. It does not authenticate callers.

Phase 3 uses [owner-scoped JSON endpoints](phase-3.md#api-reference), unpaginated local reads and safe detail messages. The following broader conventions, including pagination, uploads and structured errors, describe future protected routes.

Use JSON under `/api/v1` with multipart PDF uploads, ISO 8601 timestamps with offsets, cursor pagination and bounded page sizes. Publish OpenAPI from FastAPI schemas. Resolve the verified server session and derive ownership from its subject. Reject missing, expired or revoked sessions and invalid mutation protections. Never accept an owner ID as authorization.

| Resource | Representative operations under the version prefix |
| --- | --- |
| Identity | GET and PATCH /me and /me/preferences |
| Records | GET and POST /terms, /courses and /assignments. GET, PATCH and DELETE individual records by /{id} with dependency checks. |
| Work | POST /assignments/{id}/subtasks and /assignments/{id}/work-logs, PATCH /subtasks/{id} |
| Corrections | PATCH /work-logs/{id} with revision checks, PUT /subtasks/{id}/dependencies, PATCH /assignments/{id} for explicit completion or reopening |
| Session review | PATCH /study-sessions/{id} for locking or unlocking, POST /study-sessions/{id}/progress for partial minutes with an idempotency key |
| Comparison | GET /schedules/{id}/comparison against its base version, GET /recovery/{id} for the proposal and comparison |
| Constraints | GET and PUT /availability, GET and POST /commitments, PATCH and DELETE /commitments/{id} |
| Planning | POST /schedules/generate, GET /schedules/current and /schedules/{id}, POST /schedules/{id}/activate or /reject, GET /risks |
| Progress and recovery | Use existing assignment work logs, then POST /recovery/preview and /recovery/{id}/apply or /reject |
| AI review | [Implemented offline endpoints](phase-7.md) for import, content, analyze, review, steps, estimates, confirmation and rejection. |
| Offline 8A | POST /agent/mock with one to five authenticated reads. See the [tool registry](phase-8a.md#contract-and-scope). |
| Offline 8B | POST /agent/proposal-scope, POST /agent/proposal-intents, POST /agent/proposal-status, GET /agent/recent-drafts |
| Agent (future) | POST /agent/messages, GET /ai-proposals/{id}, POST /ai-proposals/{id}/approve or /reject |
| Calendar, deferred | GET /calendar/connect and /calendar/callback, DELETE /calendar/connection, POST /calendar/preview and /calendar/change-sets/{id}/approve or /reject |

Action suffixes share their preceding resource path. Return 201 for creation, 200 for reads or action results and 204 for empty success. Errors include a stable code, safe message, field errors and request ID. Use 401 for invalid identity, 404 for missing or inaccessible records, 403 for disallowed actions, 409 for stale versions, 422 for validation and 429 for rate limits. Use idempotency keys scoped to owner, operation and payload on retryable writes. Reject key reuse with changed content.

## Deferred calendar boundary

Use separate, revocable OAuth consent and minimal scopes. Show exact additions, edits and removals for SemesterFlow-managed events only. Connection consent and internal activation do not approve writes. Require explicit student confirmation tied to the unchanged, unexpired change set and current version. Recheck event mappings before execution. Record each operation, reconcile uncertain outcomes before retrying and report partial failures. Revoke access on disconnect and remove stored tokens.

## Open decisions

Before each affected phase, review production identity, server-side secret handling, retention and deletion windows, scheduling horizon and break defaults, risk thresholds, upload limits, Gemini model and data-processing terms, and evaluation targets. Defer calendar scopes and deployment infrastructure to separate reviews.
