# Phase 7A · Offline syllabus and assignment review

**Review scope.** Only synthetic text and a local simulation are authorized. No credentials, model requests, fees, production identities or calendar actions. The [Phase 6 baseline](phase-6.md) is merged at `182825db61658053370b85176aeb334ee620e2c9`. The deterministic planner, risk analyzer and recovery engine still consume only confirmed records.

## Owner decision and verification

The owner personally tested the application and formally accepted the supported offline scope. Phase 7A is complete effective on merge of [PR #10](https://github.com/BirGeb23/SemesterFlow-AI/pull/10). Phases 7B and 7C remain pending. PDF ingestion is deferred and unfulfilled. The owner accepts the narrow grammar, scripted suggestions and incomplete masking within synthetic local use only. Provider and audience eligibility remain unresolved. No live accuracy evidence exists. Authorized API expenditure remains $0.

The reviewed head 9159c49 matched origin. The only change since d5d86ae was the browser evidence document. We retained 139 backend and 28 frontend passes and rechecked the Playwright report for 68 single-attempt passes, totaling 235 successful executions. Both supported performance targets passed. The [reviewed CI run](https://github.com/BirGeb23/SemesterFlow-AI/actions/runs/52186153788) passed quality and database. Scheduling, risk and recovery code remains unchanged and their regression journeys passed twice. The [security reassessment](phase-2-security.md#phase-7a-pre-merge-reassessment) found no change to the conditional emulator exception.

## Personal walkthrough

Follow [Mac setup](local-development.md) through migration 0008. Sign up with a new invented example.test address and a unique throwaway password. Under Courses create Spring, January 1 through June 30, 2027, then Design. Use a separate course for each repeat of the exercise.

1. Open Design, expand **Review a syllabus** and paste the following synthetic text.

```text
Essay due 2027-03-08 16:00 UTC
Milestone: Draft due 2027-02-26 10:00 UTC
Lab due March 12
Category: Projects 40%
Assignment: Essay 10%
Requirement: Submit a bibliography
Contact tutor@example.test
```

2. Choose **Preview disclosure**. Check the line numbers and masked address. **Edit passages** cancels that intent. Remove the contact line, preview again and choose **Consent and simulate**. The six rows begin unselected. Nothing has been added to the course. The two weights have different scopes and the bibliography is for reference.
3. Open **Correct line 3**. Keep Lab, enter 2027-03-12, 12:00 and UTC. Save and check the correction label. Select Essay and Draft. Confirm just those two. Lab and three reference rows remain. Check the new summary before another batch. Discard the remaining review and reload. Only Essay and Draft were created. The dates stay as entered even if they are past. No estimate, progress or schedule was invented.
4. Paste the same six lines again before discarding the original import to see the source warning. Alternatively, paste `Essay due 2027-03-09 16:00 UTC` after confirmation. Check the March 8 existing value against March 9. Use the existing editor for an intentional change. No automatic merge occurs.
5. On Essay open **Brief and effort suggestions**. Paste the two lines below and simulate. Both rows are reference only. Discard the review.

```text
Requirement: Submit a bibliography
Duration: exam 120 minutes
```

6. Create Portfolio manually with 180 initial minutes. Choose **Simulate steps**. Review 15 + 60 + 15 = 90 minutes, a change of −90. Change the middle step to 120 and require step 1 before step 2. Choose **Recalculate balance**. Expect 150 minutes, a change of −30. Acknowledge the new balance and confirm. Check saved steps and zero actual minutes. An unfinished whole assignment can instead use **Simulate estimate**. Save a remaining estimate only after reviewing it. Blank step minutes remain unknown.
7. In another course try `Lab due 2027-11-07 01:30 America/New_York`. It needs an explicit first or second occurrence. To test freshness, create a manual assignment while a review is pending and try to confirm the old selection. Expect a stale review and no writes. Remove only your synthetic account through Account when finished.

## Ingestion and evidence

The authenticated API accepts a single text/plain UTF-8 body on the exact lower-case UUID content PUT. Next.js checks the declared length, encoding and media type. FastAPI independently checks length headers and streaming bytes. Encodings, malformed lengths, mismatches and chunked uploads without a trustworthy length fail closed. Other mutation routes retain 8 KiB. Paste limit is 65,536 bytes, 60,000 normalized characters, 500 nonblank lines at preview and 1,000 characters per line. Extraction accepts at most 40 nonblank lines. Shorten input explicitly. The server never silently crops it.

NFC text uses LF breaks and best-effort masking. Line IDs and half-open Unicode offsets refer to the normalized redacted text. Editing passages starts a new disclosure. Check it manually because masking cannot guarantee anonymity. Consent binds the owner, import, course or assignment, planning revision, purpose, operation, text, model and schema, parser and prompt versions. The simulation receives no database handle, tools or network transport.

The strict Fact schema carries kind, title, line, quotation and optional deadline or percent. Each quotation must be unique within its cited block. The validator independently recomputes the scripted grammar for every line and checks coverage and equality. It supports explicit due, deadline and submit-by forms with full ISO day, clock and UTC or an IANA area. Missing components, DST gaps and repeated times need review. Duration and availability do not establish effort or a deadline. Category and individual weight percentages must be in range. Unknown text remains visible for manual review. The grammar is deliberately narrow and cannot establish the meaning of arbitrary prose. A student correction is labeled separately. Ambiguous milestones become individual assignments only with explicit confirmation.

Exact normalized source fingerprints are compared among retained same-course imports. Normalized alphanumeric titles catch likely matches and changed instants flag conflicting revisions. Repeated source titles require correction or rejection. No fuzzy semantic matching or long-term document history. Discarding or expiring an import removes its fingerprint. Saved assignments remain available for comparison.

## API and 0008

All paths below follow /api/v1. Use the local authenticated session, exact allowed Origin and CSRF header on mutations. Supply a UUID Idempotency-Key for creation, content, analysis, suggestions and confirmation. Edits check the current digest and revision. Responses use no-store. Do not blindly repeat an uncertain request. Check the current review and course records first.

| Method and path | Contract |
| --- | --- |
| POST /syllabus-imports | course_id and optional assignment_id for a brief. Returns intent ID, limit and expiry. |
| PUT /syllabus-imports/{id}/content | Raw UTF-8. Returns exact disclosure, free slots, expiry and digest. |
| POST /syllabus-imports/{id}/analyze | Affirm consent with matching digest and ordered line IDs. Returns the full bounded review. |
| GET /syllabus-imports/{id}?page=1 | Ten rows per page. Owner only. |
| PATCH /ai-proposals/{id}/items/{line} | Reject or correct title and full deadline. Selection resets on change. |
| POST /syllabus-imports/{id}/confirm | Current digest, revision and 1–10 selected line IDs. Remaining rows need a fresh confirmation. |
| POST /assignments/{id}/decomposition or /estimate | Consent to a separate title-only simulation bound to assignment revision, model and prompt. |
| PATCH /ai-proposals/{id}/steps | Ordered local keys, outcomes, optional positive minutes and earlier prerequisites. Recomputes total, unknown count, delta and projected tasks. |
| POST /ai-proposals/{id}/confirm or /reject | Confirm exact proposal with selection or revised-balance acknowledgment as applicable, or discard. |
| DELETE /syllabus-imports/{id} | Cancel review and remove temporary evidence. Saved work survives. |

Migration 0008 creates syllabus_imports and ai_proposals with owner-scoped composite references, cascade deletion, revision counters, unique creation keys and bounded application payloads. Parsing and simulated analysis release database locks. The server re-locks and checks the active owner, target planning revision and current intent after processing. Confirmation rechecks the digest and current records inside the owner transaction. Scheduler capture supplies the same 100-task ceiling at preview and approval. A decomposition replaces one active whole task with its steps. Existing assignment and dependency services preserve logs and invalidate planning freshness once per successful request. Already split, completed or archived assignments cannot receive assisted mutations.

No original file is written. A single local process holds at most 32 outstanding redacted disclosures for at most 30 minutes. Process exit loses that memory. Simulation consumes it before evaluating. Upload reads time out after ten seconds. Unapproved candidate quotes and editable suggestions can contain short source passages. They expire after 24 hours, with read-time rejection and minute-based cleanup while the service is running. Restart resumes cleanup. Partial confirmation removes selected excerpts. Approved receipts retain IDs, origin, request and approval digests for replay and provenance. Account deletion cascades through both tables. Never put documents, credentials or raw reports in CI artifacts. The interface does not restore open reviews after a reload.

## PDF gate · blocked

Evaluated [pypdf 7.4.2 metadata](https://pypi.org/pypi/pypdf/7.4.2/json). BSD-3-Clause, Python ≥3.10, Python 3.13 classifier, no required additional runtime dependency on 3.13. The metadata returned zero listed vulnerabilities for that version at review. Recheck [upstream advisories](https://github.com/py-pdf/pypdf/security/advisories) before installation, including resource amplification in decoding and character maps. No package installed or lockfile changed.

No demonstrated, enforceable Mac and CI confinement for one parser, 256 MiB, five CPU seconds, ten elapsed seconds, no network, credentials or general filesystem. A child process alone is insufficient. The 2 MiB, 20-page, 60,000-character PDF path, rejection of encrypted, active, embedded or malformed content, scan and reading-order checks, page evidence and five-second preview target remain blocked. A separate dependency decision and isolation evidence are required before enabling it.

## Acceptance and measurements

| Gate | Evidence and boundary |
| --- | --- |
| FR-IMPORT-01 | Text paths tested for review, corrections, ownership, disclosure and deduplication. PDF gate blocked. |
| FR-IMPORT-02 | Incomplete dates, DST ambiguity, explicit corrections, existing deadlines and preserved past dates tested. |
| FR-AI-01 | Scripted decomposition and estimate edits, prerequisite validation, unknown minutes, negative balance delta and logged work preserved. Suggestions use fixed examples. |
| NFR-UPLOAD-01 | Byte limits, content mismatch, encoding, UTF-8, malformed text, process crash without a spool, cancellation and expiry exercised. |
| NFR-MODEL-01 | Strict mock output checks, safety, timeout, rate, malformed, unsupported and incomplete cases. One local attempt per analysis. No SDK, keys, live evaluation or model switching. |
| NFR-DISCLOSE-01 | Preview editing revokes prior intent. Cross-owner and stale requests fail. No remote recipient. Future provider retention disclosures require separate approval. |
| Atomicity and lifecycle | Injected failure after first insert, replay, partial reconfirmation, projected 99/100/101 tasks, in-flight erasure and cleanup retaining only provenance tested. |
| Database and regressions | 139 pytest passes including existing scheduler, risk and recovery populations, isolated PostgreSQL migrations, blank upgrade, seeded 0007 → 0008 → 0007 → 0008, emulator and account erasure. 28 Vitest passes. Ruff, mypy, ESLint, Prettier, TypeScript and production build passed locally. |
| Browser | 68/68 passed on the final implementation. See individual results below. |
| Security | uv audit checked 65 packages, no known vulnerabilities. Frontend npm audit returned zero. [Firebase CLI exception](phase-2-security.md) unchanged, seven moderate entries from three known glob and minimatch advisories. Trusted synthetic-only loopback emulator, no deployment or hosted emulator. Hosted Stage C stays disabled. |

Run `PYTHONPATH=tests:. python benchmarks/review.py` in backend with its virtual environment active. Thirty separate synthetic owners on macOS 27.0.1 arm64, Python 3.13.5, local PostgreSQL. In-process FastAPI TestClient with test identity dependency, ten explicit lines, tracemalloc enabled. First request includes first endpoint use, excludes server launch, proxy, authentication and browser. Nearest-rank p95 uses sample 29 of 30 sorted values. Memory is peak Python allocation, excluding database and browser processes.

| Operation | First ms | p95 ms | Peak bytes | Target ms |
| --- | ---: | ---: | ---: | ---: |
| Text disclosure | 29.75 | 32.98 | 383430 | <500 |
| Ten selected records | 48.72 | 58.94 | 216518 | <750 |

## Chromium and HTTP evidence

The fresh Mac Terminal Playwright report for implementation `d5d86ae` completed December 27, 2026 at 18:10 local time. It recorded 68 expected outcomes across 34 distinct titles in 486.44 seconds, one attempt each, zero failed, flaky or skipped tests and no runner errors. Earlier interrupted runs and a port collision were excluded. The corrected selectors target the destination disclosure, the evidence article and the exact correction button. The [repeat command](local-development.md#repeat-just-the-chromium-and-http-checks) uses isolated servers on 3100 and 8100. Only documentation changed afterwards.

| Journey | First | Second |
| --- | --- | --- |
| term through confirmed partial progress and reload | Pass | Pass |
| correct, re-estimate, split and explicitly finish | Pass | Pass |
| isolated contexts, archive, restore and safe deletion | Pass | Pass |
| 360px keyboard editing, overnight sleep and dated exception | Pass | Pass |
| schedule, activate, reload and advance time without progress | Pass | Pass |
| reject a replacement and prevent stale activation | Pass | Pass |
| block empty capacity and require explicit partial approval | Pass | Pass |
| preserve a locked session and isolate another student | Pass | Pass |
| shared deficit across two assignments | Pass | Pass |
| deadline shortage with later spare time | Pass | Pass |
| missing effort requests review | Pass | Pass |
| fresh evidence after confirmed work | Pass | Pass |
| recovery · missed | Pass | Pass |
| recovery · availability | Pass | Pass |
| recovery · deadline | Pass | Pass |
| recovery · prerequisites | Pass | Pass |
| recovery · lock | Pass | Pass |
| recovery · unknown | Pass | Pass |
| recovery · stale | Pass | Pass |
| recovery · mobile | Pass | Pass |
| paste with keyboard at 360px and approve one record | Pass | Pass |
| brief shows duration as reference and PDF stays disabled | Pass | Pass |
| reject oversized and encoded proxy uploads | Pass | Pass |
| ambiguous dates require correction | Pass | Pass |
| conflicting revision retains existing deadline | Pass | Pass |
| decomposition requires revised balance | Pass | Pass |
| stale selection cannot commit | Pass | Pass |
| manual entry survives unavailable analysis | Pass | Pass |
| same-origin proxy enforces session and CSRF boundaries | Pass | Pass |
| protected account requires a session | Pass | Pass |
| register, persist settings, sign out, sign in and permanently delete | Pass | Pass |
| renders the live API result and supports keyboard recheck | Pass | Pass |
| mobile failure, then retry against live FastAPI | Pass | Pass |
| local servers expose the expected public contract | Pass | Pass |

## 7B and 7C · unauthorized

The [corpus generator](../backend/benchmarks/academic_corpus.py) defines facts and line-local spans before rendering templates. Five documents each for computer science, mathematics, natural sciences, humanities, business and social sciences. There are 150 labeled items, 30 category weights and 20 separate briefs. Ten documents are held out by template. Only plain text is available. Require independent label review, adjudication, representative formats and per-discipline reporting before live evaluation.

Report one-to-one raw matches, precision ≥95%, recall ≥90%, F1, exact unambiguous dates ≥95%, weight scope ≥95%, citation support, unsupported assertions, misses, wrong deadlines, corrections per document, uncertainty, latency and cost. Require zero unsupported automatic resolutions and unauthorized effects. No model accuracy or provider latency measured.

Gemini 3.5 Flash-Lite remains provisional. Check audience and age, geography, data handling and retention, provider eligibility, terms, actual model availability and pricing before seeking separate approval. Local account deletion cannot guarantee deletion of provider safety records. Under the proposal assumptions of 12,000 input and 4,000 billed output tokens and $0.0136 per attempt, 30 one-chunk documents plus 20 briefs with two suggestion calls each means 70 calls, 840,000 input and 280,000 output tokens, $0.952. Four chunks per document plus those 40 calls and one retry each would mean 320 calls, $4.352, excluding taxes and other services. Add separate brief extraction calls if required. Reconcile actual token counts and a separately approved ceiling before any request. Current authorized expenditure is $0. Final integration requires genuine model evidence.
