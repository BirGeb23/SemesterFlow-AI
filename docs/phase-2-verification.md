# Phase 2 verification record

**Pending a successful corrected Chromium run and owner review.** See the [Mac runbook](local-development.md) and [security assessment](phase-2-security.md). This record supersedes the earlier offline-only database results.

## Results on the feature branch

- The runner twice failed to initialize native PostgreSQL 17.12 because macOS denied shmget. After the private server started from Mac Terminal, the runner verified its version, checkout data directory and empty application database list. It created semesterflow_dev, semesterflow_test and semesterflow_e2e and applied Alembic revision 0001 to each. Alembic check found no schema drift on the test target.
- The clean-schema test applied 0001, downgraded to base, checked removal, reapplied 0001 and rolled back the disposable schema in semesterflow_test. No non-test database was downgraded. Catalog inspection confirmed primary keys, unique Firebase UID and session digest, indexed lifecycle fields, checks and cascading foreign keys.
- Pytest passed all 28 cases, including eight foundation cases. The Firebase Auth emulator and PostgreSQL were both live. A separate two-process Uvicorn restart check recovered the same profile and preference using the original cookie. A separate live HTTP check through the production Next.js build on localhost port 3191 and test API port 8100 completed registration, settings update, logout, login, persistence, reauthentication and deletion. All three databases had zero application rows afterward.
- The partial deletion test injected a provider outage, then forced a real SQL transaction error in the isolated test database after provider removal. It verified the access barrier, retried a missing provider identity and checked all dependent records disappeared.
- Vitest passed all 10 cases including the seven foundation tests. Frozen uv sync, uv pip check, uv lock validation, npm ci in both JS directories, Chromium shell installation check, Ruff lint and format, mypy, ESLint, Prettier, TypeScript and the Next.js production build succeeded.
- The Firebase CLI tree retains seven moderate npm entries. See the [advisory paths and risk assessment](phase-2-security.md). No dependency override or forced remediation was applied.

## Chromium and HTTP evidence

The restricted runner passed both HTTP cases and failed all four browser launches at macOS MachPortRendezvousServer registration. This persisted after reinstalling from the lock and checking the shell binary. The Mac Terminal HTML report recorded five passes, one failure, no skips and no flaky results in 7.7 seconds. The account test reached the saved preference after reload, then stopped because Sign out matched a warning and a button. The test now uses an exact role and name. The prior report cannot verify the fix.

| Scenario | Mac report |
| --- | --- |
| Same-origin proxy, session and CSRF | Pass |
| Missing and invalid session redirects | Pass |
| Mobile registration, preferences, sign-out, login and deletion | Failed at Sign out. Corrected rerun pending |
| Live health and keyboard recheck | Pass |
| Mobile network failure then retry | Pass |
| Local server contract and CORS | Pass |

## Acceptance checklist

Pass describes the stated test scope. Partial requires additional verification. Blocked indicates that the required environment prevented execution.

| Check | Result | Evidence or remaining check |
| --- | --- | --- |
| 01 Clean PostgreSQL setup and migration | Pass | Fresh databases created and upgraded to 0001 |
| 02 Tables, keys, indexes and checks | Pass | Catalog inspection, duplicate keys, foreign key and check violations |
| 03 Repeat identity provisioning | Pass | Same owner and preferences after login on PostgreSQL |
| 04 Transaction rollback | Pass | Invalid break rolled back and original value retained |
| 05 Test database isolation | Pass | Mode guards and disposable schema rollback verified |
| 06 Registration and login | Pass | Emulator REST and API contract, including duplicate and wrong password |
| 07 Invalid identity evidence | Pass | Mismatched UID, expired and malformed provider evidence rejected |
| 08 Protected resources | Pass | Mac browser redirect plus unauthorized API rejection |
| 09 Session creation and rotation | Pass | Digest stored, new cookie issued and old session denied |
| 10 Logout and revocation | Pass | Replayed cookie rejected and disabled identity remained denied |
| 11 Idle and absolute cutoffs | Pass | Injected times at two and 24 hours including recent activity |
| 12 Emulator isolation | Pass | Invalid environment combinations and production emulator rejected |
| 13 Cross-user reads | Pass | Two owners and separate preference values on PostgreSQL |
| 14 Cross-user writes | Pass | Foreign fields and cross-account confirmation rejected |
| 15 CSRF and cookies | Pass | Missing proof, wrong Origin, HTTPS Secure, HttpOnly and SameSite checked |
| 16 Data minimization | Pass | Mapped records, validation, client assets and sampled logs inspected |
| 17 Account deletion | Pass | Fresh matching identity, DELETE confirmation and cascading cleanup |
| 18 Interrupted deletion | Pass | Provider and database failures followed by safe reconciliation |
| 19 Profile and preference persistence | Pass | Fresh application instance and independent Uvicorn restart |
| 20 Invalid preferences | Pass | Invalid zone, zero break and inverted durations rejected |
| 21 Reload after changes | Pass | Mac report reached sign-out after verifying saved break on reload |
| 22 Expired session UX | Partial | Real expiry returns 401. Browser redirected with invalid cookie. Timed idle browser check remains manual |
| 23 Keyboard and mobile | Pass | Keyboard recheck and mobile retry passed in Mac report |
| 24 Automated API and UI tests | Pass | 28 of 28 Pytest, 10 of 10 Vitest |
| 25 Chromium authentication | Partial | Redirects passed. Corrected lifecycle test needs Mac rerun |
| 26 Foundation regression | Pass | Foundation unit, browser and HTTP scenarios passed |
| 27 Static checks | Pass | Lint, formatting and type checks in both applications |
| 28 Production build | Pass | Next.js generated the application and proxy |
| 29 Reproducible setup | Pass | Locked dependencies, private PostgreSQL, emulator and production web stack started |
| 30 Review and approval | Pending | Keep the feature PR unmerged until verification and explicit approval |

## Manual verification after automation

Use separate browser profiles for two invented accounts. Confirm different settings after sign-out and sign-in. Restart FastAPI without stopping PostgreSQL or the emulator and verify saved values. With one session idle for two hours, request a protected page and verify return to sign-in. Delete one account after reauthentication and verify the other still works. Delete both test accounts before stopping the emulator. Record counts and redacted errors only. Production identity, export policy and real student onboarding require separate review.
